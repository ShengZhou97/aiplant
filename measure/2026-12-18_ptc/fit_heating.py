"""PTC 升温曲线拟合。运行：.venv/Scripts/python.exe -X utf8 measure/2026-12-18_ptc/fit_heating.py（要装 scipy）"""
from pathlib import Path
import re, sys, numpy as np
from scipy.optimize import curve_fit
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]; plt.rcParams["axes.unicode_minus"] = False
D = Path(__file__).parent
src, out = D / "PTC20261218.txt", D / "PTC20261218_fit.png"
t, T = [], []
for line in open(src, encoding="utf-8", errors="ignore"):
    m = re.match(r"\s*(\d+):(\d+)\s+当前\s+([-\d.]+)", line)
    if m: t.append(int(m[1]) * 60 + int(m[2])); T.append(float(m[3]))
t, T = np.array(t, float) / 60, np.array(T)   # minutes
i0 = int(np.argmin(T[: int(len(T) * 0.4)]))
print("start", t[0], "end", t[-1], "min at", t[i0], T[i0])
# slope to find onset
d = np.gradient(T, t)
for k in range(i0, min(i0 + 60, len(T)), 5): print(f"{t[k]:.2f} {T[k]:.2f} slope {d[k]:.2f}/min")
th, Th = t[i0:] - t[i0], T[i0:]
# model A: first order from minimum
fA = lambda x, Tinf, tau: Tinf + (Th[0] - Tinf) * np.exp(-x / tau)
pA, _ = curve_fit(fA, th, Th, p0=[50, 5])
# model B: two time constants (heat goes through plastic): series 2-pole step response with dead time
def fB(x, Tinf, t1, t2, td):
    x = np.clip(x - td, 0, None)
    g = 1 - (t1 * np.exp(-x / t1) - t2 * np.exp(-x / t2)) / (t1 - t2)
    return Th[0] + (Tinf - Th[0]) * g
pB, cB = curve_fit(fB, th, Th, p0=[48, 4, 1.5, 0.3], maxfev=20000)
eB = np.sqrt(np.diag(cB))
rA = np.sqrt(np.mean((fA(th, *pA) - Th) ** 2)); rB = np.sqrt(np.mean((fB(th, *pB) - Th) ** 2))
print("A: Tinf %.2f tau %.2f rms %.2f" % (*pA, rA))
print("B: Tinf %.2f±%.2f t1 %.2f t2 %.2f td %.2f rms %.2f" % (pB[0], eB[0], pB[1], pB[2], pB[3], rB))
# prediction test: fit B on first 6 min only, predict the end
m6 = th <= 6
p6, _ = curve_fit(fB, th[m6], Th[m6], p0=[48, 4, 1.5, 0.3], maxfev=20000)
print("B fit on first 6 min -> Tinf %.2f (actual end %.2f)" % (p6[0], Th[-1]))
m9 = th <= 9
p9, _ = curve_fit(fB, th[m9], Th[m9], p0=[48, 4, 1.5, 0.3], maxfev=20000)
print("B fit on first 9 min -> Tinf %.2f" % p9[0])
x = np.linspace(0, 30, 400)
fig, ax = plt.subplots(figsize=(9, 5.2))
ax.plot(t - t[i0], T, ".", ms=3, color="#888", label="实测（每 2 秒）")
ax.plot(x, fB(x, *pB), color="#d1495b", lw=2, label=f"物理模型拟合：最终约 {pB[0]:.1f}°C")
ax.plot(x, fB(x, *p6), "--", color="#2e86ab", lw=1.5, label=f"只用前 6 分钟预测：{p6[0]:.1f}°C")
ax.axhline(pB[0], color="#d1495b", lw=0.6, ls=":")
ax.set_xlabel("通电后时间（分钟，按读数最低点算起）"); ax.set_ylabel("挂耳温度 °C")
ax.set_title("PTC 不开风扇：挂耳升温曲线（2026-12-18）"); ax.grid(alpha=0.3); ax.legend()
ax.set_xlim(-t[i0] + t[0], 30)
fig.tight_layout(); fig.savefig(out, dpi=130)
print("saved", out)
