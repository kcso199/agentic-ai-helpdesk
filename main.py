"""CLI chạy agent bằng model thật được cấu hình trong .env."""

import argparse
import json
from dataclasses import asdict

from agent import run_agent
from model import APIModel


def main() -> int:
    parser = argparse.ArgumentParser(description="Helpdesk Agent - Nhà sách Trang Mới")
    parser.add_argument("question", help="Câu hỏi của khách hàng")
    parser.add_argument("--budget", type=int, default=8, help="Số lần gọi model tối đa, gồm cả phân loại")
    parser.add_argument("--repeat-limit", type=int, default=3)
    parser.add_argument("--repeat-window", type=int, default=6)
    args = parser.parse_args()
    try:
        model = APIModel.from_env()
        result = run_agent(
            args.question, model, budget=args.budget,
            repeat_limit=args.repeat_limit, repeat_window=args.repeat_window,
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    return 0 if result.stop_reason == "final_answer" else 1


if __name__ == "__main__":
    raise SystemExit(main())
