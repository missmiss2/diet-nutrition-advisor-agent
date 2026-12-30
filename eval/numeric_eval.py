"""数值准确率对比评测：本项目（RAG+工具） vs 纯模型直答。

题库：eval/goldset.json（42 题，标准值取自公开食物成分表，且与项目库双源一致）
评分：热量相对误差 ≤5%，蛋白质绝对误差 ≤1.0g，两项都对才算该题正确。
用法：python eval/numeric_eval.py <start> <end>   # 分批跑，结果增量写入
"""
import json, os, re, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
from dotenv import load_dotenv
load_dotenv(os.path.join(ROOT, ".env"))

GOLD_PATH = os.environ.get("GOLD_PATH", os.path.join(ROOT, "eval", "goldset.json"))
OUT_PATH = os.path.join(ROOT, "eval", "numeric_eval_result.json")

sys_prompt = "你是一名营养知识助手。请直接回答用户关于食物营养成分的问题，用简洁的中文。"


def parse_answer(text):
    kcal = prot = None
    m = re.search(r"([\d]+(?:\.\d+)?)\s*(?:kcal|千卡|大卡|卡路里)", text, re.I)
    if m:
        kcal = float(m.group(1))
    else:
        m = re.search(r"热量[^0-9]{0,8}([\d]+(?:\.\d+)?)", text)
        if m:
            kcal = float(m.group(1))
    m = re.search(r"蛋白质?[^0-9]{0,10}([\d]+(?:\.\d+)?)\s*(?:g|克|g/)", text, re.I)
    if m:
        prot = float(m.group(1))
    else:
        m = re.search(r"蛋白质?[^0-9]{0,10}([\d]+(?:\.\d+)?)", text)
        if m:
            prot = float(m.group(1))
    return kcal, prot


def score(item, kcal, prot):
    ok_k = kcal is not None and abs(kcal - item["gold_kcal"]) / item["gold_kcal"] <= 0.05
    ok_p = prot is not None and abs(prot - item["gold_protein"]) <= 1.0
    return ok_k, ok_p


def main():
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    end = int(sys.argv[2]) if len(sys.argv) > 2 else 10 ** 6

    gold = json.load(open(GOLD_PATH, encoding="utf-8"))
    data = json.load(open(OUT_PATH, encoding="utf-8")) if os.path.exists(OUT_PATH) else {}

    from agent.react_agent import ReactAgent
    from model.factory import chat_model
    from langchain_core.messages import SystemMessage, HumanMessage

    agent = ReactAgent()

    for item in gold[start:end]:
        key = str(item["id"])
        if key in data and data[key].get("agent") and data[key].get("pure"):
            continue
        q = f"{item['ask_name']}每100克的热量和蛋白质分别是多少？"
        rec = {"id": item["id"], "category": item["category"], "ask": q,
               "gold_kcal": item["gold_kcal"], "gold_protein": item["gold_protein"]}

        t0 = time.time()
        try:
            a_text = "".join(agent.execute_stream(q))
        except Exception as e:
            a_text = f"[ERROR] {e}"
        rec["agent"] = a_text
        rec["agent_sec"] = round(time.time() - t0, 1)

        t1 = time.time()
        try:
            p_msg = chat_model.invoke([SystemMessage(content=sys_prompt), HumanMessage(content=q)])
            p_text = str(p_msg.content)
        except Exception as e:
            p_text = f"[ERROR] {e}"
        rec["pure"] = p_text
        rec["pure_sec"] = round(time.time() - t1, 1)

        for mode in ("agent", "pure"):
            k, p = parse_answer(rec[mode])
            ok_k, ok_p = score(item, k, p)
            rec[mode + "_kcal"] = k
            rec[mode + "_protein"] = p
            rec[mode + "_ok_kcal"] = ok_k
            rec[mode + "_ok_protein"] = ok_p
            rec[mode + "_correct"] = bool(ok_k and ok_p)

        data[key] = rec
        json.dump(data, open(OUT_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"[{item['id']:>2}] {item['ask_name']:<8s} gold {item['gold_kcal']:.0f}/{item['gold_protein']:.1f} "
              f"| agent {rec['agent_kcal']}/{rec['agent_protein']} {'✓' if rec['agent_correct'] else '×'} "
              f"| pure {rec['pure_kcal']}/{rec['pure_protein']} {'✓' if rec['pure_correct'] else '×'}")

    done = len(data)
    print(f"\nfinished {done}/{len(gold)}")
    if done == len(gold):
        a = sum(1 for v in data.values() if v["agent_correct"])
        p = sum(1 for v in data.values() if v["pure_correct"])
        print(f"本方案 {a}/{done} = {a / done * 100:.1f}%  纯模型 {p}/{done} = {p / done * 100:.1f}%")


if __name__ == "__main__":
    main()
