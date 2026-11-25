import numpy as np
import matplotlib.pyplot as plt
from scipy.signal import cont2discrete

Jm = 0.093
Bm = 0.008
Kb = 0.6
Kt = 0.7274
Ra = 0.6
La = 0.006

A = np.array([
    [-Ra/La,  0,  -Kb/La],
    [0,       0,   1     ],
    [Kt/Jm,   0,  -Bm/Jm ]
])
B = np.array([[1/La], [0], [0]])
C = np.eye(3)
D = np.zeros((3, 1))

Ts = 0.001

Ad, Bd, Cd, Dd, _ = cont2discrete((A, B, C, D), dt=Ts, method='zoh')

print(f"Ts = {Ts*1000:.3f} ms  (fs = {1/Ts:.1f} Hz)\n")
print("Ad =")
print(Ad)
print("\nBd =")
print(Bd)

Ea_step = 12.0
t_final = 30.0
N = int(t_final / Ts)

x = np.zeros((3, 1))
U = Ea_step * np.ones(N)

Y = np.zeros((N, 3))
for k in range(N):
    y_k = Cd @ x + Dd * U[k]
    Y[k, :] = y_k.flatten()
    x = Ad @ x + Bd * U[k]

t = np.arange(N) * Ts
Ia, theta, omega = Y[:, 0], Y[:, 1], Y[:, 2]

fig, axs = plt.subplots(3, 1, figsize=(8, 9), sharex=True)

axs[0].plot(t, Ia, 'b')
axs[0].set_ylabel('Ia (A)')
axs[0].grid(True)

axs[1].plot(t, theta, 'g')
axs[1].set_ylabel(r'$\theta$ (rad)')
axs[1].grid(True)

axs[2].plot(t, omega, 'r')
axs[2].set_ylabel(r'$\omega$ (rad/s)')
axs[2].set_xlabel('Tempo (s)')
axs[2].grid(True)

fig.suptitle(f'Modelo discreto (Ts={Ts*1000:.1f}ms) - degrau de {Ea_step}V - Referencia p/ HIL')
plt.tight_layout()
plt.savefig('resposta_degrau_discreto.png', dpi=150)
plt.show()

dados = np.column_stack((np.arange(N), t, U, Ia, theta, omega))
np.savetxt(
    'referencia_dispositivo_hil.csv',
    dados,
    delimiter=',',
    header='k,tempo_s,Ea_V,Ia_A,theta_rad,omega_rad_s',
    comments=''
)

print(f"\n{N} amostras geradas ({t_final}s @ {1/Ts:.0f}Hz)")
print("Referencia salva em referencia_dispositivo_hil.csv")
print("Figura salva em resposta_degrau_discreto.png")

print("\n--- Matrizes para o firmware (Arduino/C) ---")
print("float Ad[3][3] = {")
for row in Ad:
    print("  {" + ", ".join(f"{v:.10f}f" for v in row) + "},")
print("};")
print("float Bd[3] = {" + ", ".join(f"{v:.10f}f" for v in Bd.flatten()) + "};")
