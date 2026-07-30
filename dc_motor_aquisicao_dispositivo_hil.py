import sys
import time

import serial

PORTA = 'COM3'
BAUD = 115200
ARQUIVO_SAIDA = 'dispositivo_hil_capturado.csv'
TIMEOUT_LINHA = 2.0
TIMEOUT_INATIVIDADE = 10.0


def main():
    print(f"Conectando em {PORTA} @ {BAUD} baud...")
    ser = serial.Serial(PORTA, BAUD, timeout=TIMEOUT_LINHA)
    time.sleep(2)
    ser.reset_input_buffer()

    print("Enviando RUN...")
    ser.write(b"RUN\n")

    linhas_csv = []
    header_encontrado = False
    ultimo_dado = time.time()

    while True:
        if time.time() - ultimo_dado > TIMEOUT_INATIVIDADE:
            print(f"ERRO: {TIMEOUT_INATIVIDADE:.0f}s sem receber dados da Pico.")
            ser.close()
            sys.exit(1)

        linha = ser.readline().decode('utf-8', errors='ignore').strip()
        if not linha:
            continue

        ultimo_dado = time.time()
        print(linha)

        if linha.startswith("Simulacao ja executada"):
            print("\nA Pico ja rodou a simulacao neste boot.")
            print("Reinicie a placa (botao reset ou desconecta/reconecta USB) e rode o script de novo.")
            ser.close()
            sys.exit(1)

        if linha.startswith("k,tempo_s"):
            header_encontrado = True
            linhas_csv.append(linha)
            continue

        if header_encontrado:
            if linha == "FIM":
                break
            linhas_csv.append(linha)

    ser.close()

    with open(ARQUIVO_SAIDA, 'w') as f:
        f.write('\n'.join(linhas_csv) + '\n')

    print(f"\n{len(linhas_csv) - 1} amostras capturadas.")
    print(f"Salvo em {ARQUIVO_SAIDA}")


if __name__ == '__main__':
    main()
