import numpy as np
import matplotlib.pyplot as plt
from scipy.signal import StateSpace, lsim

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

B = np.array([
    [1/La],
    [0],
    [0]
])

C = np.eye(3)
D = np.zeros((3, 1))

sys = StateSpace(A, B, C, D)

print("Matriz A:")
print(A)

autovalores = np.linalg.eigvals(A)
print("\nAutovalores (rad/s):")
for lam in autovalores:
    print(f"  {lam:.4f}")

nao_zero = autovalores[np.abs(autovalores) > 1e-6]
polo_rapido = nao_zero[np.argmax(np.abs(nao_zero))]
tau_min = 1 / abs(polo_rapido)

print(f"\nPolo mais rapido: {polo_rapido:.4f} rad/s")
print(f"Constante de tempo minima (tau_min): {tau_min*1000:.3f} ms")
print("\nPeriodo de amostragem sugerido (regra 10-30x mais rapido):")
print(f"  T_max (10x): {tau_min/10*1000:.3f} ms  ->  fs = {10/tau_min:.1f} Hz")
print(f"  T_min (30x): {tau_min/30*1000:.3f} ms  ->  fs = {30/tau_min:.1f} Hz")

Ea_step = 12.0
t_final = 30.0
dt = 0.001
t = np.arange(0, t_final, dt)
u = Ea_step * np.ones_like(t)

t_out, y_out, x_out = lsim(sys, U=u, T=t)

Ia = y_out[:, 0]
theta = y_out[:, 1]
omega = y_out[:, 2]

fig, axs = plt.subplots(3, 1, figsize=(8, 9), sharex=True)

axs[0].plot(t_out, Ia, 'b')
axs[0].set_ylabel('Ia (A)')
axs[0].grid(True)

axs[1].plot(t_out, theta, 'g')
axs[1].set_ylabel(r'$\theta$ (rad)')
axs[1].grid(True)

axs[2].plot(t_out, omega, 'r')
axs[2].set_ylabel(r'$\omega$ (rad/s)')
axs[2].set_xlabel('Tempo (s)')
axs[2].grid(True)

fig.suptitle(f'Resposta ao degrau de tensao de armadura ({Ea_step} V) - Modelo continuo')
plt.tight_layout()
plt.savefig('resposta_degrau_continuo.png', dpi=150)
plt.show()

dados = np.column_stack((t_out, u, Ia, theta, omega))
np.savetxt(
    'referencia_dispositivo_hil.csv',
    dados,
    delimiter=',',
    header='tempo_s,Ea_V,Ia_A,theta_rad,omega_rad_s',
    comments=''
)

print("\nDados salvos em referencia_dispositivo_hil.csv")
print("Figura salva em resposta_degrau_continuo.png")
