const int N = 5000;
const float Ts = 0.001f;
const float Ea = 12.0f;

float Ad[3][3] = {
  {0.9044714970f, 0.0000000000f, -0.0951460187f},
  {0.0000037832f, 1.0000000000f,  0.0009998298f},
  {0.0074418510f, 0.0000000000f,  0.9995356697f},
};
float Bd[3] = {0.1585836326f, 0.0000002119f, 0.0006305391f};

float x[3] = {0.0f, 0.0f, 0.0f};

float buf_Ia[N];
float buf_theta[N];
float buf_omega[N];

bool simulacaoFeita = false;

void setup() {
  Serial.begin(115200);
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, LOW);

  unsigned long inicio = millis();
  while (!Serial && millis() - inicio < 3000) {
    delay(10);
  }

  Serial.println();
  Serial.println("=====================================");
  Serial.println(" Dispositivo de HIL - Modelo discreto do motor DC");
  Serial.println(" Envie RUN para iniciar a simulacao");
  Serial.println("=====================================");
}

void loop() {
  if (Serial.available() > 0) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    cmd.toUpperCase();

    if (cmd == "RUN") {
      if (simulacaoFeita) {
        Serial.println("Simulacao ja executada. Regrave/reinicie a placa para rodar de novo.");
      } else {
        rodarSimulacao();
        despejarDados();
        simulacaoFeita = true;
      }
    } else {
      Serial.print("Comando desconhecido: ");
      Serial.println(cmd);
    }
  }
}

void rodarSimulacao() {
  digitalWrite(LED_BUILTIN, HIGH);
  Serial.println("Rodando simulacao (5s em tempo real)...");

  const unsigned long Ts_us = (unsigned long)(Ts * 1e6f);
  unsigned long proximo = micros();

  for (int k = 0; k < N; k++) {
    proximo += Ts_us;
    while ((long)(micros() - proximo) < 0) {
    }

    buf_Ia[k]    = x[0];
    buf_theta[k] = x[1];
    buf_omega[k] = x[2];

    float x_novo[3];
    for (int i = 0; i < 3; i++) {
      x_novo[i] = Bd[i] * Ea;
      for (int j = 0; j < 3; j++) {
        x_novo[i] += Ad[i][j] * x[j];
      }
    }
    x[0] = x_novo[0];
    x[1] = x_novo[1];
    x[2] = x_novo[2];
  }

  digitalWrite(LED_BUILTIN, LOW);
  Serial.println("Simulacao concluida.");
}

void despejarDados() {
  Serial.println("k,tempo_s,Ea_V,Ia_A,theta_rad,omega_rad_s");
  for (int k = 0; k < N; k++) {
    Serial.print(k);
    Serial.print(",");
    Serial.print(k * Ts, 6);
    Serial.print(",");
    Serial.print(Ea, 4);
    Serial.print(",");
    Serial.print(buf_Ia[k], 8);
    Serial.print(",");
    Serial.print(buf_theta[k], 8);
    Serial.print(",");
    Serial.println(buf_omega[k], 8);
  }
  Serial.println("FIM");
}
