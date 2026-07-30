import numpy as np
import matplotlib.pyplot as plt

ARQUIVO_SIMULADO = 'referencia_dispositivo_hil.csv'
ARQUIVO_HIL = 'dispositivo_hil_capturado.csv'


def carregar(caminho):
    dados = np.loadtxt(caminho, delimiter=',', skiprows=1)
    k = dados[:, 0]
    t = dados[:, 1]
    Ia = dados[:, 3]
    theta = dados[:, 4]
    omega = dados[:, 5]
    return k, t, Ia, theta, omega


k_sim, t_sim, Ia_sim, theta_sim, omega_sim = carregar(ARQUIVO_SIMULADO)
k_hil, t_hil, Ia_hil, theta_hil, omega_hil = carregar(ARQUIVO_HIL)

if len(k_sim) != len(k_hil):
    print(f"AVISO: numero de amostras diferente (simulado={len(k_sim)}, HIL={len(k_hil)}). Comparando ate o menor.")

N = min(len(k_sim), len(k_hil))
t = t_sim[:N]

fig, axs = plt.subplots(3, 1, figsize=(9, 10), sharex=True)

axs[0].plot(t, Ia_sim[:N], 'b-', label='Simulado (Python)')
axs[0].plot(t, Ia_hil[:N], 'r--', label='Dispositivo de HIL (Pico)')
axs[0].set_ylabel('Ia (A)')
axs[0].legend()
axs[0].grid(True)

axs[1].plot(t, theta_sim[:N], 'b-', label='Simulado (Python)')
axs[1].plot(t, theta_hil[:N], 'r--', label='Dispositivo de HIL (Pico)')
axs[1].set_ylabel(r'$\theta$ (rad)')
axs[1].legend()
axs[1].grid(True)

axs[2].plot(t, omega_sim[:N], 'b-', label='Simulado (Python)')
axs[2].plot(t, omega_hil[:N], 'r--', label='Dispositivo de HIL (Pico)')
axs[2].set_ylabel(r'$\omega$ (rad/s)')
axs[2].set_xlabel('Tempo (s)')
axs[2].legend()
axs[2].grid(True)

fig.suptitle('Comparacao: Simulacao (Python) x Dispositivo de HIL (Pico)')
plt.tight_layout()
plt.savefig('comparacao_simulacao_dispositivo_hil.png', dpi=150)
plt.show()

print(f"{N} amostras comparadas.")
print("Grafico salvo em comparacao_simulacao_dispositivo_hil.png")
