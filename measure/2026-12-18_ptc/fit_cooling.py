"""PTC 降温曲线拟合 + 反推相对发热功率。运行：.venv/Scripts/python.exe -X utf8 measure/2026-12-18_ptc/fit_cooling.py（要装 scipy）"""
from pathlib import Path
import re, numpy as np
from scipy.optimize import curve_fit
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]; plt.rcParams["axes.unicode_minus"] = False
M = str(Path(__file__).parent) + "/"
# heating (first file, board time)
th, Th = [], []
for l in open(M + "PTC20261218.txt", encoding="utf-8", errors="ignore"):
    m = re.match(r"\s*(\d+):(\d+)\s+当前\s+([-\d.]+)", l)
    if m: th.append(int(m[1]) * 60 + int(m[2])); Th.append(float(m[3]))
th, Th = np.array(th) / 60, np.array(Th); i0 = int(np.argmin(Th[:200])); th, Th = th[i0:] - th[i0], Th[i0:]
# cooling (after marker)
tc, Tc, on = [], [], False
for l in open(M + "PTC20261218_cont.txt", encoding="utf-8"):
    if "断电" in l: on = True; continue
    m = re.match(r"(\d+):(\d+):(\d+)\t.*当前\s+([-\d.]+)", l)
    if on and m: tc.append(int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])); Tc.append(float(m[4]))
tc, Tc = (np.array(tc) - tc[0]) / 60, np.array(Tc)
# cooling: two-exponential decay to ambient (fast node + slow node), plus delay
def fc(x, Ta, a1, t1, a2, t2): return Ta + a1 * np.exp(-x / t1) + a2 * np.exp(-x / t2)
pc, cc = curve_fit(fc, tc, Tc, p0=[13, 50, 6, -10, 1.5], maxfev=50000)
ec = np.sqrt(np.diag(cc)); rc = np.sqrt(np.mean((fc(tc, *pc) - Tc) ** 2))
print("cool fit: Ta %.2f±%.2f  a1 %.1f t1 %.2f±%.2f  a2 %.1f t2 %.2f  rms %.3f" % (pc[0], ec[0], pc[1], pc[2], ec[2], pc[3], pc[4], rc))
def f1(x, Ta, a, t): return Ta + a * np.exp(-x / t)
m = tc > 6; p1, c1 = curve_fit(f1, tc[m], Tc[m], p0=[13, 50, 6]); print("single-exp tail (t>6min): Ta %.2f tau %.2f" % (p1[0], p1[2]))
Ta, tau = pc[0], pc[2]
# relative heating power from single-node energy balance: P ∝ tau*dT/dt + (T-Ta)
from scipy.signal import savgol_filter
Ts = savgol_filter(Th, 31, 2); dT = np.gradient(Ts, th)
Prel = tau * dT + (Ts - Ta); Prel /= Prel.max()
for k in range(0, len(th), 30): print(f"t {th[k]:5.1f} T {Ts[k]:5.1f} P/Pmax {Prel[k]:.2f}  R/Rmin {1/max(Prel[k],1e-3)*Prel.max():.2f}")
fig, ax = plt.subplots(1, 2, figsize=(12, 4.8))
ax[0].plot(tc, Tc, ".", ms=3, color="#888", label="实测降温")
ax[0].plot(tc, fc(tc, *pc), color="#2e86ab", lw=2, label=f"拟合：τ慢 {pc[2]:.1f} min，τ快 {pc[4]:.1f} min，室温 {pc[0]:.1f}°C")
ax[0].set_xlabel("断电后时间（分钟）"); ax[0].set_ylabel("挂耳温度 °C"); ax[0].set_title("降温曲线"); ax[0].legend(); ax[0].grid(alpha=.3)
ax[1].plot(th, Prel, color="#d1495b", lw=2)
ax[1].set_xlabel("通电后时间（分钟）"); ax[1].set_ylabel("相对发热功率 P/P最大"); ax[1].set_title("从升温曲线反推的发热功率（只有形状，没有绝对值）")
ax[1].set_ylim(0, 1.1); ax[1].grid(alpha=.3)
fig.tight_layout(); fig.savefig(M + "PTC20261218_cool_power.png", dpi=120); print("saved")
