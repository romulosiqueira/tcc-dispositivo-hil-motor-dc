const int LED1_PIN = 14;
const int LED2_PIN = 15;

unsigned long ultimoPiscar = 0;
bool estadoLed = false;
unsigned long contador = 0;

void setup() {
  Serial.begin(115200);
  pinMode(LED_BUILTIN, OUTPUT);
  pinMode(LED1_PIN, OUTPUT);
  pinMode(LED2_PIN, OUTPUT);
  digitalWrite(LED1_PIN, LOW);
  digitalWrite(LED2_PIN, LOW);

  unsigned long inicio = millis();
  while (!Serial && millis() - inicio < 3000) {
    delay(10);
  }

  Serial.println();
  Serial.println("=====================================");
  Serial.println(" Teste de Serial - placa iniciada!");
  Serial.println(" Comandos: LED1 ON | LED1 OFF");
  Serial.println("           LED2 ON | LED2 OFF");
  Serial.println("=====================================");
}

void loop() {
  if (millis() - ultimoPiscar >= 1000) {
    ultimoPiscar = millis();
    estadoLed = !estadoLed;
    digitalWrite(LED_BUILTIN, estadoLed);

    contador++;
    Serial.print("Heartbeat #");
    Serial.print(contador);
    Serial.print(" | millis: ");
    Serial.println(millis());
  }

  if (Serial.available() > 0) {
    String recebido = Serial.readStringUntil('\n');
    recebido.trim();
    recebido.toUpperCase();

    if (recebido == "LED1 ON") {
      digitalWrite(LED1_PIN, HIGH);
      Serial.println("LED1 -> ON");
    } else if (recebido == "LED1 OFF") {
      digitalWrite(LED1_PIN, LOW);
      Serial.println("LED1 -> OFF");
    } else if (recebido == "LED2 ON") {
      digitalWrite(LED2_PIN, HIGH);
      Serial.println("LED2 -> ON");
    } else if (recebido == "LED2 OFF") {
      digitalWrite(LED2_PIN, LOW);
      Serial.println("LED2 -> OFF");
    } else {
      Serial.print("Recebido -> ");
      Serial.println(recebido);
      Serial.print("Eco       -> ");
      Serial.println(recebido);
    }
  }
}
