"""Conferencia da bancada antes dos ensaios.

Verifica, sem alterar nada de forma permanente:
  1. se a Pico e a ESP32 estao conectadas e em quais portas;
  2. qual versao de firmware a Pico esta executando (pelo cabecalho do comando CAPTURA);
  3. se a ESP32 esta com o sketch esp32_pwm_serial (responde "OK DIR" e "OK PWM").

Uso (Serial Monitor fechado):
    python confere_bancada.py
    python confere_bancada.py --pico COM5 --esp COM4
"""
import argparse
import re
import time

import serial
import serial.tools.list_ports as lp

FW_ESPERADO = "CICLO4-2026-10-23"
RE_INI = re.compile(r"CAPTURA_INI n (\d+) Ts (\S+) Ia0 (\S+) omega0 (\S+)(?: fw (\S+))?")


def acha_portas():
    pico = esp = None
    for p in lp.comports():
        hw = (p.hwid or "").upper()
        if "2E8A" in hw:                                   # VID da Raspberry Pi
            pico = p.device
        elif "10C4" in hw or "1A86" in hw or "CP210" in (p.description or "").upper():
            esp = p.device                                 # CP210x ou CH340 da ESP32
    return pico, esp


def envia(ser, cmd, espera=0.3):
    ser.write((cmd + "\n").encode())
    time.sleep(espera)


def le_ate(ser, teste, limite):
    t0 = time.time()
    vistas = []
    while time.time() - t0 < limite:
        s = ser.readline().decode(errors="ignore").strip()
        if s:
            vistas.append(s)
            r = teste(s)
            if r:
                return r, vistas
    return None, vistas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pico", default=None)
    ap.add_argument("--esp", default=None)
    args = ap.parse_args()

    print("Portas seriais encontradas:")
    for p in lp.comports():
        print(f"  {p.device}: {p.description}")
    auto_pico, auto_esp = acha_portas()
    pico_porta, esp_porta = args.pico or auto_pico, args.esp or auto_esp
    print(f"\nPico: {pico_porta or 'NAO ENCONTRADA'}   |   ESP32: {esp_porta or 'NAO ENCONTRADA'}\n")
    ok = True

    if pico_porta:
        try:
            with serial.Serial(pico_porta, 115200, timeout=0.3) as pico:
                envia(pico, "STOP")
                envia(pico, "PARAMS 0.093 0.008 0.6 0.7274 0.6 0.006 0.000100")
                envia(pico, "MODO FRACAO")
                envia(pico, "TELEM 0.1")
                pico.reset_input_buffer()
                envia(pico, "RUN", 0.3)
                envia(pico, "CAPTURA 10", 0.0)
                m, vistas = le_ate(pico, RE_INI.search, 4)
                envia(pico, "STOP")
                if m is None:
                    ok = False
                    print("PICO: nao respondeu ao comando CAPTURA. O firmware gravado NAO e o final.")
                    print("      ultimas linhas recebidas:", vistas[-4:])
                else:
                    fw = m.group(5)
                    if fw == FW_ESPERADO:
                        print(f"PICO: firmware {fw}  -> OK, e a versao final.")
                    else:
                        ok = False
                        print(f"PICO: firmware '{fw}'  -> NAO e a versao final ({FW_ESPERADO}). Regrave o .uf2 final.")
        except serial.SerialException as e:
            ok = False
            print(f"PICO: nao foi possivel abrir {pico_porta} ({e}). Feche o Serial Monitor.")
    else:
        ok = False
        print("PICO: nao encontrada. Conecte o cabo USB.")

    if esp_porta:
        try:
            with serial.Serial(esp_porta, 115200, timeout=0.3) as esp:
                # A ESP32 reinicia ao abrir a porta e leva alguns segundos para ficar pronta;
                # comandos enviados antes disso se perdem, por isso a espera e as tentativas.
                le_ate(esp, lambda s: s.startswith("PRONTO"), 6)
                r1 = r2 = None
                v1 = v2 = []
                for _ in range(3):
                    envia(esp, "DIR 0")
                    r1, v1 = le_ate(esp, lambda s: s.startswith("OK DIR"), 2)
                    envia(esp, "PWM 20000 0")
                    r2, v2 = le_ate(esp, lambda s: s.startswith("OK PWM"), 2)
                    if r1 and r2:
                        break
                if r1 and r2:
                    print("ESP32: sketch esp32_pwm_serial respondendo -> OK.")
                else:
                    ok = False
                    print("ESP32: nao respondeu como o esp32_pwm_serial. Grave esse sketch antes dos ensaios 1 e 2.")
                    print("       linhas recebidas:", (v1 + v2)[-4:])
        except serial.SerialException as e:
            ok = False
            print(f"ESP32: nao foi possivel abrir {esp_porta} ({e}). Feche o Serial Monitor.")
    else:
        ok = False
        print("ESP32: nao encontrada. Conecte o cabo USB.")

    print("\nBancada pronta para os ensaios." if ok else "\nBancada AINDA NAO esta pronta (veja acima).")


if __name__ == "__main__":
    main()
