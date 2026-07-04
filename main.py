#!/usr/bin/env python3
"""Run a small dialogue between two different models."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
from pathlib import Path

from llm_client import chat


ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"
RUNS_DIR = ROOT / "runs"


def load_config() -> dict:
    if CONFIG_PATH.exists():
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))


def system_prompt(name: str, peer_name: str, mode: str) -> str:
    if mode == "debate":
        role = "指出风险、追问遗漏，并给出更稳妥的替代建议"
    elif mode == "collaborate":
        role = "补全对方遗漏的信息，并把讨论往可执行结论推进"
    else:
        role = "清楚回应对方观点，并保持讨论聚焦"
    return (
        f"你是{name}。你正在和{peer_name}进行模型间对话。"
        f"你的任务是：{role}。"
        "每次回复控制在 180 个中文字符以内，只说本轮最关键的内容。"
    )


def render_run(topic: str, transcript: list[dict]) -> str:
    lines = [f"# Dual Model Talk Run", "", f"Topic: {topic}", ""]
    for item in transcript:
        lines.append(f"## Round {item['round']} - {item['speaker']}")
        lines.append("")
        lines.append(item["content"])
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_summary(topic: str, transcript: list[dict], path: Path) -> str:
    last_items = transcript[-2:] if len(transcript) >= 2 else transcript
    lines = [
        "双模型对话已完成。",
        f"主题：{topic}",
        f"轮次：{len(transcript)}",
        f"记录：{path}",
        "",
        "最后两轮要点：",
    ]
    for item in last_items:
        content = item["content"].replace("\n", " ").strip()
        if len(content) > 180:
            content = content[:180] + "..."
        lines.append(f"- {item['speaker']}: {content}")
    return "\n".join(lines)


def save_run(topic: str, transcript: list[dict]) -> Path:
    RUNS_DIR.mkdir(exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = RUNS_DIR / f"{stamp}.md"
    path.write_text(render_run(topic, transcript), encoding="utf-8")
    return path


def send_to_codex(text: str) -> tuple[bool, str]:
    result = subprocess.run(["/usr/bin/pbcopy"], input=text, text=True)
    if result.returncode != 0:
        return False, "failed to copy summary to clipboard"

    script = """
tell application id "com.openai.codex" to activate
delay 0.25
tell application "System Events"
    keystroke "v" using command down
    delay 0.1
    key code 36
end tell
"""
    send_result = subprocess.run(["/usr/bin/osascript", "-e", script], text=True, capture_output=True)
    if send_result.returncode != 0:
        return False, (send_result.stderr or send_result.stdout).strip()
    return True, "sent"


def run_dialogue(config: dict, topic: str, rounds: int, dry_run: bool = False) -> list[dict]:
    model_a = config["model_a"]
    model_b = config["model_b"]
    mode = config.get("mode", "debate")
    temperature = float(config.get("temperature", 0.3))
    transcript: list[dict] = []
    last_message = f"讨论主题：{topic}"

    for round_index in range(1, rounds + 1):
        speaker = model_a if round_index % 2 == 1 else model_b
        peer = model_b if round_index % 2 == 1 else model_a
        speaker_name = speaker.get("name", f"model-{round_index}")

        messages = [
            {"role": "system", "content": system_prompt(speaker_name, peer.get("name", "peer"), mode)},
            {"role": "user", "content": last_message},
        ]

        if dry_run:
            content = f"[dry-run] {speaker_name} would respond to: {last_message[:80]}"
        else:
            content = chat(speaker, messages, temperature=temperature)

        transcript.append({"round": round_index, "speaker": speaker_name, "content": content})
        last_message = f"上一轮{speaker_name}说：{content}\n请回应并推进讨论。"
        print(f"\n[{round_index}/{rounds}] {speaker_name}\n{content}", flush=True)

    return transcript


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a dialogue between two configured models.")
    parser.add_argument("topic", nargs="?", default="如何减少我和 AI 对话时的上下文浪费？")
    parser.add_argument("--rounds", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--print-summary", action="store_true", help="Print a compact summary after saving the run.")
    parser.add_argument("--send-summary", action="store_true", help="Paste the compact summary into the active Codex window.")
    parser.add_argument("--send-full", action="store_true", help="Paste the full transcript into Codex. Use only for short tests.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config = load_config()
    rounds = args.rounds or int(config.get("rounds", 4))
    transcript = run_dialogue(config, args.topic, rounds, dry_run=args.dry_run)
    path = save_run(args.topic, transcript)
    print(f"\nSaved: {path}")

    summary = render_summary(args.topic, transcript, path)
    if args.print_summary:
        print(f"\n{summary}")

    if args.send_summary or args.send_full:
        payload = render_run(args.topic, transcript) if args.send_full else summary
        ok, message = send_to_codex(payload)
        print(f"Sent to Codex: {'yes' if ok else 'no'} {message}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
