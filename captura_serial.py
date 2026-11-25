"""Captura simultanea da telemetria da Pico e do encoder lido pela ESP32.

Uso (portas conforme o Gerenciador de Dispositivos):
    python captura_serial.py --pico COM5 --esp COM4 --iniciar --tempo 30

Gera dois CSVs com o mesmo relogio do PC (coluna t_pc, em segundos):
    <saida>_pico.csv  e  <saida>_esp.csv
"""
import argparse
import csv
import re
import threading
import time

import serial

RE_PICO = re.compile(
    r"^T\s+(\S+)\s+Ia\s+(\S+)\s+theta\s+(\S+)\s+omega\s+(\S+)\s+"
    r"Vmedio\s+(\S+)\s+FreqPWM\s+(\S+)\s+estado\s+(\S+)\s+direcao\s+(\S+)"
)
RE_ESP_PASSO = re.compile(r"duty=(\d+)\s+dir=(\d)")
RE_ESP_MED = re.compile(
    r"freqA=(\S+)\s+Hz\s+omega_enc=(\S+)\s+rad/s\s+sentido=([+-])"
)


def le_pico(porta, t0, arq, parar, log):
    with serial.Serial(porta, 115200, timeout=0.2) as ser, open(
        arq, "w", newline=""
    ) as f:
        w = csv.writer(f)
        w.writerow(
            ["t_pc", "t_modelo", "Ia", "theta", "omega", "Vmedio", "FreqPWM",
             "estado", "direcao"]
        )
        log["pico"] = ser
        while not parar.is_set():
            linha = ser.readline().decode(errors="ignore").strip()
            if not linha:
                continue
            t = time.perf_counter() - t0
            m = RE_PICO.match(linha)
            if m:
                w.writerow([f"{t:.4f}", *m.groups()])
            else:
                print(f"[pico] {linha}")
        f.flush()


def le_esp(porta, t0, arq, parar, log=None):
    duty, direcao = "", ""
    with serial.Serial(porta, 115200, timeout=0.2) as ser, open(
        arq, "w", newline=""
    ) as f:
        if log is not None:
            log["esp"] = ser
        w = csv.writer(f)
        w.writerow(["t_pc", "duty", "dir", "freqA_Hz", "omega_enc", "sentido"])
        f_pi = open(arq.replace("_esp.csv", "_pi.csv"), "w", newline="")
        w_pi = csv.writer(f_pi)
        w_pi.writerow(["t_pc", "t_esp_ms", "ref", "omega", "u", "pos_rad"])
        f_enc = open(arq.replace("_esp.csv", "_enc.csv"), "w", newline="")
        w_enc = csv.writer(f_enc)
        w_enc.writerow(["tipo", "t_pc", "t_us", "v1", "v2"])
        while not parar.is_set():
            linha = ser.readline().decode(errors="ignore").strip()
            if not linha:
                continue
            t = time.perf_counter() - t0
            if linha.startswith("ENC,") or linha.startswith("STEP,"):
                partes = linha.split(",")
                w_enc.writerow([partes[0], f"{t:.4f}", partes[1],
                                partes[2], partes[3] if len(partes) > 3 else ""])
                continue
            if linha.startswith("PI,") and not linha.startswith("PI,t_ms"):
                w_pi.writerow([f"{t:.4f}", *linha.split(",")[1:]])
                continue
            m = RE_ESP_PASSO.search(linha)
            if m:
                duty, direcao = m.groups()
                print(f"[esp] {linha}")
                continue
            m = RE_ESP_MED.search(linha)
            if m:
                w.writerow([f"{t:.4f}", duty, direcao, *m.groups()])
            else:
                print(f"[esp] {linha}")
        f.flush()
        f_pi.close()
        f_enc.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pico", required=True, help="porta da Pico, ex: COM5")
    ap.add_argument("--esp", required=True, help="porta da ESP32, ex: COM4")
    ap.add_argument("--saida", default="captura", help="prefixo dos arquivos")
    ap.add_argument("--iniciar", action="store_true",
                    help="envia PARAMS e RUN para a Pico antes de abrir a ESP32")
    ap.add_argument("--ts", default="0.0001", help="periodo de amostragem (s)")
    ap.add_argument("--tempo", type=float, default=0,
                    help="duracao em segundos (0 = ate Ctrl+C)")
    ap.add_argument("--modo", choices=["media", "chaveado", "fracao"], default=None,
                    help="modo de entrada do modelo (padrao do firmware: chaveado)")
    ap.add_argument("--motor", default=None,
                    help="conjunto de parametros de validar_outro_motor.MOTORES (padrao: motor base)")
    ap.add_argument("--telem", type=float, default=None,
                    help="intervalo da telemetria em segundos de tempo do modelo")
    args = ap.parse_args()

    t0 = time.perf_counter()
    parar = threading.Event()
    log = {}

    th_pico = threading.Thread(
        target=le_pico,
        args=(args.pico, t0, f"{args.saida}_pico.csv", parar, log),
        daemon=True,
    )
    th_pico.start()
    time.sleep(1.5)

    if args.iniciar:
        ser = log["pico"]
        params = "0.093 0.008 0.6 0.7274 0.6 0.006"
        if args.motor:
            from validar_outro_motor import MOTORES
            m_ = MOTORES[args.motor]
            params = " ".join(f"{m_[k]:.9g}" for k in ("Jm", "Bm", "Kb", "Kt", "Ra", "La"))
        ser.write(f"PARAMS {params} {args.ts}\n".encode())
        time.sleep(0.3)
        if args.modo:
            ser.write(f"MODO {args.modo.upper()}\n".encode())
            time.sleep(0.3)
        if args.telem:
            ser.write(f"TELEM {args.telem}\n".encode())
            time.sleep(0.3)
        ser.write(b"RUN\n")
        time.sleep(0.3)

    # Abrir a porta da ESP32 costuma reinicia-la, o que dispara a sequencia.
    th_esp = threading.Thread(
        target=le_esp,
        args=(args.esp, t0, f"{args.saida}_esp.csv", parar, log),
        daemon=True,
    )
    th_esp.start()

    # Sketches que esperam o comando de inicio ("S") comecam aqui, com a Pico
    # ja em RUN; os demais ignoram o caractere.
    if args.iniciar:
        time.sleep(2.5)  # tempo da ESP32 reiniciar apos abrir a porta
        if "esp" in log:
            log["esp"].write(b"S")

    print("Capturando. Ctrl+C para parar.")
    try:
        if args.tempo > 0:
            time.sleep(args.tempo)
        else:
            while True:
                time.sleep(0.5)
    except KeyboardInterrupt:
        pass

    if args.iniciar:
        log["pico"].write(b"STOP\n")
        time.sleep(0.3)
    parar.set()
    th_pico.join()
    th_esp.join()
    print(f"Salvo: {args.saida}_pico.csv e {args.saida}_esp.csv")


if __name__ == "__main__":
    main()
