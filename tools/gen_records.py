# -*- coding: utf-8 -*-
"""从 HTML 中把确定性随机生成的 100 组数据导出为 JSON 与 BG 帧文本。
与本仓库 awx-dashboard.html 内置数据完全一致（同一 LCG、同一生成逻辑）。
"""
import json, math, os

# ---- 与 JS 一致的确定性 LCG ----
_seed = 20251220
MASK = 0x7fffffff
def rnd():
    global _seed
    _seed = (_seed * 1103515245 + 12345) & MASK
    return _seed / MASK

N = 100
STEP_SEC = 60
BJ = 8 * 3600
START_UTC = 1765368000  # 2025-12-10 12:00:00 UTC = 北京时间 2025-12-10 20:00:00
# 校验：Date.UTC(2025,11,10,12,0,0)
import datetime
dt_utc = datetime.datetime(2025,12,10,12,0,0,tzinfo=datetime.timezone.utc)
assert int(dt_utc.timestamp()) == START_UTC, (int(dt_utc.timestamp()), START_UTC)

RAW = []
for i in range(N):
    ts = START_UTC + i * STEP_SEC
    vals = {
        "TEMPA": round(22 + 5.5*math.sin(i/12) + 1.1*math.sin(i/3.2) + (rnd()-0.5)*1.2, 1),
        "HUMIA": max(0, min(100, round(68 - 9*math.sin(i/12) + (rnd()-0.5)*7))),
        "PRESA": round(1005.6 + 2.2*math.sin(i/30) + 0.4*math.sin(i/7) + (rnd()-0.5)*0.6, 1),
        "WSPDA": round(max(0.0, 3.9 + 2.6*math.sin(i/8+0.5) + 1.4*math.sin(i/2.7) + (rnd()-0.5)*2.2), 1),
        "WDIRA": round((200 + 70*math.sin(i/6) + (rnd()-0.5)*44 + 360) % 360),
        "VISIA": max(200, min(99999, round(8200 + 2600*math.sin(i/22) + (rnd()-0.5)*1600))),
        "PRECA": round(rnd()*1.6, 1) if (i % 23 == 7 and rnd() < 0.75) else 0,
    }
    qcs = {"TEMPA":0,"HUMIA":0,"PRESA":0,"WSPDA":0,"WDIRA":0,"VISIA":0,"PRECA":0}
    vX = round(12.5 + 0.12*math.sin(i/5) + (rnd()-0.5)*0.08, 1)
    wA = round(14 + 7*math.sin(i/9) + (rnd()-0.5)*1.5, 1)
    RAW.append({"ts": ts, "vals": vals, "qcs": qcs, "z": 0, "vX": vX, "wA": wA})

# ---- 注入质控样本（与 JS 相同）----
RAW[23]["vals"]["HUMIA"] = None; RAW[23]["qcs"]["HUMIA"] = 8
RAW[28]["vals"]["PRECA"] = None; RAW[28]["qcs"]["PRECA"] = 8
RAW[44]["qcs"]["TEMPA"] = 1
RAW[57]["qcs"]["PRESA"] = 1; RAW[57]["vals"]["PRESA"] = round(RAW[57]["vals"]["PRESA"] + 0.3, 1)
RAW[72]["vals"]["WSPDA"] = 999; RAW[72]["qcs"]["WSPDA"] = 2
RAW[33]["qcs"]["WDIRA"] = 1
RAW[45]["z"] = 1; RAW[45]["vX"] = 11.7
RAW[81]["vals"]["VISIA"] = None; RAW[81]["qcs"]["VISIA"] = 8

# ---- 北京时格式化 ----
def bj_dt(ts):
    d = datetime.datetime.fromtimestamp(ts + BJ, tz=datetime.timezone.utc)
    return d
def fc(x):
    return f"{x:02d}"
def bj_compact(ts):
    d = bj_dt(ts)
    return f"{d.year}{fc(d.month)}{fc(d.day)}{fc(d.hour)}{fc(d.minute)}{fc(d.second)}"
def bj_readable(ts):
    d = bj_dt(ts)
    return f"{d.year}-{fc(d.month)}-{fc(d.day)} {fc(d.hour)}:{fc(d.minute)}:{fc(d.second)}"

# ---- BG 帧构建（与 buildFrame 一致）----
def build_frame(rec):
    obs = bj_compact(rec["ts"])
    tempa = rec["vals"]["TEMPA"]
    val_str = "////" if tempa is None else str(round(tempa * 10)).zfill(4)
    qc_str = str(rec["qcs"]["TEMPA"] if rec["qcs"]["TEMPA"] is not None else 0)
    z_str = str(rec["z"])
    vX = rec["vX"]; wA = rec["wA"]
    prefix = f"BG,001,54511,395600,1163400,00050,03,YTMP,000,{obs},001,001,04,TEMPA,{val_str},{qc_str},z,{z_str},xA,DC,xE,{vX},wA,{wA},"
    s = sum(ord(ch) for ch in prefix)
    SUM = str(s % 10000).zfill(4)
    return {"text": prefix + SUM + ",ED", "obs": obs, "val": val_str, "qc": qc_str, "z": z_str, "sum": SUM}

# ---- 输出 JSON ----
records = []
for rec in RAW:
    f = build_frame(rec)
    records.append({
        "index": len(records),
        "obs_time_bj": bj_readable(rec["ts"]),
        "obs_compact": f["obs"],
        "vals": {k: rec["vals"][k] for k in ["TEMPA","HUMIA","PRESA","WSPDA","WDIRA","VISIA","PRECA"]},
        "qc": {k: rec["qcs"][k] for k in ["TEMPA","HUMIA","PRESA","WSPDA","WDIRA","VISIA","PRECA"]},
        "status": {"z": rec["z"], "xA": "DC", "xE": rec["vX"], "wA": rec["wA"]},
        "bg_frame": f["text"],
        "check_code": f["sum"]
    })

outdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(outdir, exist_ok=True)

with open(os.path.join(outdir, "records.json"), "w", encoding="utf-8") as fp:
    json.dump(records, fp, ensure_ascii=False, indent=2)

with open(os.path.join(outdir, "records_bg.txt"), "w", encoding="utf-8") as fp:
    for rec in records:
        fp.write(rec["bg_frame"] + "\n")

print("生成完成：")
print("  data/records.json     ", len(records), "条")
print("  data/records_bg.txt   ", len(records), "条")
print("示例 第1条帧：", records[0]["bg_frame"])
print("示例 第24条帧：", records[23]["bg_frame"])   # 湿度缺测
print("示例 第46条帧：", records[45]["bg_frame"])   # 自检异常
print("示例 第73条帧：", records[72]["bg_frame"])   # 风速错误
