import numpy as np

ARQUIVO_SIMULADO = 'referencia_dispositivo_hil.csv'
ARQUIVO_HIL = 'dispositivo_hil_capturado.csv'
ARQUIVO_SAIDA = 'validacao_metricas.csv'

UNIDADES = {'Ia': 'A', 'theta': 'rad', 'omega': 'rad/s'}


def carregar(caminho):
    dados = np.loadtxt(caminho, delimiter=',', skiprows=1)
    return {
        'Ia': dados[:, 3],
        'theta': dados[:, 4],
        'omega': dados[:, 5],
    }


sim = carregar(ARQUIVO_SIMULADO)
hil = carregar(ARQUIVO_HIL)

N = min(len(sim['Ia']), len(hil['Ia']))
if len(sim['Ia']) != len(hil['Ia']):
    print(f"AVISO: numero de amostras diferente (simulado={len(sim['Ia'])}, Dispositivo de HIL={len(hil['Ia'])}). Comparando ate {N}.")

linhas = []
print(f"{'Estado':<10} {'Erro max abs':>16} {'RMSE':>16} {'Erro % (faixa)':>16}")
print("-" * 62)

for estado in ('Ia', 'theta', 'omega'):
    y_sim = sim[estado][:N]
    y_hil = hil[estado][:N]
    erro = y_hil - y_sim

    erro_max = np.max(np.abs(erro))
    rmse = np.sqrt(np.mean(erro ** 2))
    faixa = y_sim.max() - y_sim.min()
    erro_pct = (erro_max / faixa * 100) if faixa > 0 else float('nan')

    linhas.append((estado, erro_max, rmse, erro_pct))
    unidade = UNIDADES[estado]
    print(f"{estado:<10} {erro_max:>13.6e} {unidade:<3}{rmse:>13.6e} {unidade:<3}{erro_pct:>13.4f}%")

with open(ARQUIVO_SAIDA, 'w') as f:
    f.write('estado,unidade,erro_max_abs,rmse,erro_percentual_faixa\n')
    for estado, erro_max, rmse, erro_pct in linhas:
        f.write(f"{estado},{UNIDADES[estado]},{erro_max},{rmse},{erro_pct}\n")

print(f"\nResumo salvo em {ARQUIVO_SAIDA}")
