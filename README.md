# Dispositivo de interface de Hardware-in-the-loop para motores CC com encoder

Código do Trabalho de Conclusão de Curso de Rômulo José Araújo Rodrigues Siqueira
(Engenharia de Computação, Instituto de Computação, Universidade Federal de Alagoas, 2026),
orientado pelo Prof. Me. Rodrigo José Sarmento Peixoto e coorientado pelo
Prof. Dr. Maurício Beltrão de Rossiter Corrêa.

O dispositivo emula, em tempo real, um motor CC com escovas e o seu encoder para um
controlador externo. Ele recebe os sinais de PWM e de sentido de rotação, executa o modelo
discreto do motor e devolve os canais A e B de um encoder incremental em quadratura.
O hardware é uma placa compatível com a Raspberry Pi Pico (RP2040) com um estágio de saída
em dreno aberto.

## Estrutura

| Pasta / arquivo | Conteúdo |
|---|---|
| `firmware/` | Firmware do dispositivo em C (SDK do RP2040). O núcleo 0 executa o modelo a cada período de amostragem; o núcleo 1 cuida da USB, dos comandos e da telemetria. `dispositivo_hil.uf2` é o binário final usado nos ensaios do TCC. |
| `esp32_*/` | Programas da ESP32, usada como controlador externo nos ensaios: geração de PWM por serial, controle PI de velocidade, reprodução dos controles dos artigos de Rahman e Yahya (2021) e de Bitriá e Palacín (2022) e validação do encoder. |
| `dc_motor_*.py`, `simular_*.py`, `reproducao_*.py`, `validar_*.py` | Modelo do motor, discretização, simulação de referência e comparação com o dispositivo. |
| `analisa_*.py`, `digitaliza_*.py` | Análise dos ensaios e comparação com os resultados publicados nos artigos. |
| `captura_*.py`, `confere_bancada.py`, `varredura_ts.py`, `pior_caso.py` | Aquisição pela serial e ensaios de tempo real. |
| `figura*.py`, `figuras/` | Geração das figuras do TCC. |

## Compilação do firmware

Requer o [Raspberry Pi Pico SDK](https://github.com/raspberrypi/pico-sdk) e o CMake.

```bash
cd firmware
mkdir build && cd build
cmake ..
make dispositivo_hil_baremetal
```

Para gravar sem compilar, conecte a placa com o botão BOOTSEL pressionado e copie
`firmware/dispositivo_hil.uf2` para a unidade que aparecer.

## Dados

Os arquivos de captura dos ensaios não estão incluídos por causa do tamanho. Os scripts de
análise esperam esses arquivos na pasta `capturas/`.
