"""ESP32 Virtual Lab - panel de simulación y envío MQTT."""
from __future__ import annotations

import json
import queue
import ssl
import time
import uuid
from collections import deque
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk
import paho.mqtt.client as mqtt

from lab_config import load_config
from sim_core import (
    EVENT_FILE, TELEMETRY_FILE, append_jsonl, export_evidence,
    ipv4_for, make_sample, network_interfaces, now_iso,
)

CONFIG = load_config()

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

BG = "#101827"
PANEL = "#172337"
PANEL2 = "#1F3046"
TXT = "#EAF2FC"
MUTED = "#A9B9CF"
TEAL = "#36CEB5"
RED = "#F27F87"


class ESP32App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("ESP32 Virtual Lab | Laboratorio IoT")
        self.geometry("1130x785")
        self.minsize(990, 690)
        self.configure(fg_color=BG)
        self.powered = False
        self.rebooting = False
        self.paused = False
        self.boot_id = "-"
        self.boot_started = 0.0
        self.last_sample = 0.0
        self.sequence = 0
        self.sample_count = 0
        self.mqtt_acked = 0
        self.mqtt_connected = False
        self.mqtt_client = None
        self.active_mqtt_generation = 0
        self.messages = queue.Queue()
        self.samples = deque(maxlen=50)
        self.last_data = None
        self.show_log_line("Aplicación lista. El ESP32 virtual está apagado.")
        self._build_ui()
        self.after(150, self._handle_mqtt_messages)
        self.after(250, self._tick)
        self.after(500, self._refresh_network)
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color=BG)
        header.pack(fill="x", padx=26, pady=(20, 8))
        ctk.CTkLabel(header, text="ESP32  /  VIRTUAL LAB", font=("Segoe UI", 26, "bold"),
                     text_color=TXT).pack(side="left")
        ctk.CTkLabel(header, text="SIMULADOR PYTHON  •  NO ES HARDWARE REAL",
                     text_color=MUTED, font=("Segoe UI", 11)).pack(side="right", pady=7)
        self.tabs = ctk.CTkTabview(self, fg_color=PANEL, segmented_button_fg_color=PANEL2,
                                   segmented_button_selected_color="#256A80",
                                   segmented_button_unselected_color=PANEL2)
        self.tabs.pack(expand=True, fill="both", padx=22, pady=(0, 16))
        for name in ("Control", "Red y MQTT", "Evidencias"):
            self.tabs.add(name)
        self._build_control(self.tabs.tab("Control"))
        self._build_network(self.tabs.tab("Red y MQTT"))
        self._build_evidence(self.tabs.tab("Evidencias"))
        self.footer = ctk.CTkLabel(self, text="Sin conexión MQTT • La IP del ESP32 virtual es la del equipo anfitrión.",
                                    text_color=MUTED, anchor="w", font=("Segoe UI", 11))
        self.footer.pack(fill="x", padx=28, pady=(0, 12))

    def _panel(self, parent, title: str):
        outer = ctk.CTkFrame(parent, fg_color=PANEL2, corner_radius=14)
        ctk.CTkLabel(outer, text=title, text_color=TXT,
                     font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=16, pady=(13, 7))
        return outer

    def _build_control(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_columnconfigure(1, weight=1)
        parent.grid_rowconfigure(2, weight=1)
        state = self._panel(parent, "Estado del dispositivo")
        state.grid(row=0, column=0, padx=(12, 7), pady=10, sticky="nsew")
        self.power_label = ctk.CTkLabel(state, text="● APAGADO", text_color=RED,
                                        font=("Segoe UI", 20, "bold"))
        self.power_label.pack(anchor="w", padx=17, pady=(2, 7))
        buttons = ctk.CTkFrame(state, fg_color="transparent")
        buttons.pack(fill="x", padx=14, pady=(0, 12))
        self.power_btn = ctk.CTkButton(buttons, text="Encender", width=115, fg_color="#177E6E",
                                       hover_color="#146B5E", command=self._toggle_power)
        self.power_btn.pack(side="left", padx=(0, 8))
        self.reboot_btn = ctk.CTkButton(buttons, text="Reiniciar", width=105,
                                        command=self._reboot, state="disabled")
        self.reboot_btn.pack(side="left", padx=(0, 8))
        self.pause_btn = ctk.CTkButton(buttons, text="Pausar", width=102,
                                       fg_color="#536680", command=self._toggle_pause, state="disabled")
        self.pause_btn.pack(side="left")
        self.uptime_label = ctk.CTkLabel(state, text="Uptime: 0 s   |   Sesión: -", text_color=MUTED)
        self.uptime_label.pack(anchor="w", padx=17, pady=(0, 12))

        readings = self._panel(parent, "Lecturas de sensores")
        readings.grid(row=0, column=1, padx=(7, 12), pady=10, sticky="nsew")
        self.temp_label = ctk.CTkLabel(readings, text="-- °C", font=("Segoe UI", 32, "bold"), text_color=TEAL)
        self.temp_label.pack(side="left", expand=True, padx=12, pady=(2, 18))
        self.hum_label = ctk.CTkLabel(readings, text="-- %", font=("Segoe UI", 32, "bold"), text_color="#A7C5FA")
        self.hum_label.pack(side="left", expand=True, padx=12, pady=(2, 18))

        sensors = self._panel(parent, "Simulación de sensores")
        sensors.grid(row=1, column=0, padx=(12, 7), pady=8, sticky="nsew")
        ctk.CTkLabel(sensors, text="Modo de lecturas", text_color=MUTED).pack(anchor="w", padx=17)
        self.mode = ctk.StringVar(value="Automático")
        self.mode_menu = ctk.CTkOptionMenu(sensors, variable=self.mode,
                                             values=["Automático", "Manual", "Falla de sensor"],
                                             command=lambda value: self._event("Modo: " + value))
        self.mode_menu.pack(fill="x", padx=17, pady=(4, 9))
        self.temp_slider = ctk.CTkSlider(sensors, from_=0, to=50, number_of_steps=100)
        self.temp_slider.set(4.5)
        self.temp_slider.pack(fill="x", padx=17, pady=(9, 2))
        self.manual_temp_label = ctk.CTkLabel(sensors, text="Temperatura manual: 4.5 °C", text_color=MUTED)
        self.manual_temp_label.pack(anchor="w", padx=17)
        self.hum_slider = ctk.CTkSlider(sensors, from_=0, to=100, number_of_steps=100)
        self.hum_slider.set(65)
        self.hum_slider.pack(fill="x", padx=17, pady=(6, 2))
        self.manual_hum_label = ctk.CTkLabel(sensors, text="Humedad manual: 65 %", text_color=MUTED)
        self.manual_hum_label.pack(anchor="w", padx=17, pady=(0, 10))
        self.temp_slider.configure(command=lambda value: self.manual_temp_label.configure(
            text=f"Temperatura manual: {value:.1f} °C"))
        self.hum_slider.configure(command=lambda value: self.manual_hum_label.configure(
            text=f"Humedad manual: {value:.0f} %"))

        cadence = self._panel(parent, "Generación y transmisión")
        cadence.grid(row=1, column=1, padx=(7, 12), pady=8, sticky="nsew")
        ctk.CTkLabel(cadence, text="Intervalo entre muestras", text_color=MUTED).pack(anchor="w", padx=17)
        self.interval = ctk.StringVar(value="5")
        ctk.CTkOptionMenu(cadence, variable=self.interval, values=["1", "3", "5", "10", "30"],
                          command=lambda value: self._event(f"Intervalo: {value} s")).pack(
            fill="x", padx=17, pady=(5, 12))
        ctk.CTkButton(cadence, text="Generar lectura ahora", command=self._manual_sample,
                      fg_color="#256A80").pack(fill="x", padx=17)
        self.count_label = ctk.CTkLabel(cadence, text="Generadas: 0    |    Confirmadas por MQTT: 0",
                                        text_color=MUTED)
        self.count_label.pack(anchor="w", padx=17, pady=(13, 11))

        log_panel = self._panel(parent, "Eventos recientes")
        log_panel.grid(row=2, column=0, columnspan=2, padx=12, pady=(8, 11), sticky="nsew")
        self.live_log = ctk.CTkTextbox(log_panel, fg_color="#111C2C", font=("Consolas", 12))
        self.live_log.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.live_log.configure(state="disabled")
        for line in self._history:
            self._append_live_log(line)

    def _build_network(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_columnconfigure(1, weight=1)
        ips = self._panel(parent, "Direcciones IP detectadas")
        ips.grid(row=0, column=0, padx=(12, 7), pady=12, sticky="nsew")
        self.eth_ip_label = ctk.CTkLabel(ips, text="Ethernet: Detectando...", font=("Consolas", 16), text_color=TEAL)
        self.eth_ip_label.pack(anchor="w", padx=16, pady=(8, 6))
        self.wifi_ip_label = ctk.CTkLabel(ips, text="Wi-Fi: Detectando...", font=("Consolas", 16))
        self.wifi_ip_label.pack(anchor="w", padx=16, pady=(0, 10))
        self.ip_details = ctk.CTkTextbox(ips, height=135, fg_color="#111C2C", font=("Consolas", 11))
        self.ip_details.pack(fill="both", expand=True, padx=15, pady=(3, 13))
        self.ip_details.configure(state="disabled")
        note = self._panel(parent, "Qué representa la IP del ESP32 virtual")
        note.grid(row=0, column=1, padx=(7, 12), pady=12, sticky="nsew")
        ctk.CTkLabel(note, text=(
            "El programa corre en esta laptop. Su ESP32 virtual\n"
            "comparte la IP del adaptador Ethernet de Windows.\n\n"
            "La interfaz Ethernet se elige en\n"
            "configuracion_lab.json (ethernet_adapter).\n\n"
            "La conexión a ThingsBoard Cloud utiliza la\n"
            "ruta de Internet elegida por Windows (Wi-Fi)."),
            text_color=MUTED, justify="left", anchor="w").pack(anchor="w", padx=16, pady=(8, 18))

        broker = self._panel(parent, "Conexión MQTT (real, no simulada)")
        broker.grid(row=1, column=0, columnspan=2, padx=12, pady=(0, 12), sticky="nsew")
        controls = ctk.CTkFrame(broker, fg_color="transparent")
        controls.pack(fill="x", padx=15, pady=(0, 10))
        controls.grid_columnconfigure(1, weight=1)
        controls.grid_columnconfigure(3, weight=1)
        self.target = ctk.StringVar(value="Broker local (Ethernet)")
        ctk.CTkLabel(controls, text="Destino", text_color=MUTED).grid(row=0, column=0, sticky="w", padx=5, pady=5)
        ctk.CTkOptionMenu(controls, variable=self.target,
                          values=["Broker local (Ethernet)", "ThingsBoard Cloud (Wi-Fi)"],
                          width=242, command=self._target_changed).grid(row=0, column=1, sticky="ew", padx=5, pady=5)
        ctk.CTkLabel(controls, text="Servidor / IP", text_color=MUTED).grid(row=0, column=2, sticky="w", padx=5)
        self.host_input = ctk.CTkEntry(controls, placeholder_text="IP del broker")
        self.host_input.insert(0, CONFIG["broker_host"])
        self.host_input.grid(row=0, column=3, sticky="ew", padx=5, pady=5)
        ctk.CTkLabel(controls, text="Puerto", text_color=MUTED).grid(row=1, column=0, sticky="w", padx=5)
        self.port_input = ctk.CTkEntry(controls)
        self.port_input.insert(0, str(CONFIG["broker_port"]))
        self.port_input.grid(row=1, column=1, sticky="ew", padx=5, pady=5)
        ctk.CTkLabel(controls, text="Topic", text_color=MUTED).grid(row=1, column=2, sticky="w", padx=5)
        self.topic_input = ctk.CTkEntry(controls)
        self.topic_input.insert(0, CONFIG["mqtt_topic"])
        self.topic_input.grid(row=1, column=3, sticky="ew", padx=5, pady=5)
        ctk.CTkLabel(controls, text="Token ThingsBoard", text_color=MUTED).grid(row=2, column=0, sticky="w", padx=5)
        self.token_input = ctk.CTkEntry(controls, placeholder_text="Solo si conectas a ThingsBoard", show="•")
        self.token_input.grid(row=2, column=1, columnspan=3, sticky="ew", padx=5, pady=5)
        self.mqtt_btn = ctk.CTkButton(controls, text="Conectar MQTT", command=self._toggle_mqtt)
        self.mqtt_btn.grid(row=3, column=0, columnspan=2, sticky="ew", padx=5, pady=(9, 1))
        self.mqtt_label = ctk.CTkLabel(controls, text="Sin conexión", text_color=RED)
        self.mqtt_label.grid(row=3, column=2, columnspan=2, sticky="w", padx=7)
        ctk.CTkLabel(broker, text=(
            "Red local: MQTT 1883 sin cifrar, SOLO dentro del switch aislado y autorizado. "
            "Nube: MQTT/TLS 8883 con certificado verificado. "
            "El broker local requiere un servicio MQTT real (ej. Mosquitto)."),
            text_color=MUTED, wraplength=920, justify="left").pack(anchor="w", padx=20, pady=(2, 13))

    def _build_evidence(self, parent):
        panel = self._panel(parent, "Registros y exportación forense")
        panel.pack(fill="x", padx=13, pady=13)
        ctk.CTkLabel(panel, text=(
            "Se registran las lecturas generadas y eventos en archivos JSONL.\n"
            "Puedes generar JSON, CSV y un manifiesto SHA-256 para documentar la adquisición."),
            text_color=MUTED, justify="left").pack(anchor="w", padx=18, pady=8)
        self.evidence_label = ctk.CTkLabel(panel, text=f"Telemetría: {TELEMETRY_FILE}\nEventos: {EVENT_FILE}",
                                            text_color=TXT, justify="left")
        self.evidence_label.pack(anchor="w", padx=18, pady=8)
        ctk.CTkButton(panel, text="Exportar JSON + CSV + SHA-256", command=self._export,
                      fg_color="#177E6E").pack(anchor="w", padx=18, pady=11)
        ctk.CTkLabel(panel, text=(
            "Nota: el manifiesto prueba los hashes de los archivos exportados. "
            "Para preservar un original frente a un atacante con acceso a la laptop, "
            "deberás copiar el respaldo a una ubicación externa confiable (por ejemplo Pinata/IPFS) "
            "antes del ataque. Esta versión todavía NO sube automáticamente a Pinata."),
            wraplength=860, text_color=MUTED, justify="left").pack(anchor="w", padx=18, pady=(8, 17))
        self.export_message = ctk.CTkTextbox(parent, height=170, fg_color="#111C2C", font=("Consolas", 12))
        self.export_message.pack(fill="both", expand=True, padx=17, pady=(0, 17))
        self.export_message.insert("end", "Todavía no se ha exportado evidencia.\n")
        self.export_message.configure(state="disabled")

    def show_log_line(self, msg: str):
        if not hasattr(self, "_history"):
            self._history = []
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        self._history.append(line)
        self._history = self._history[-150:]
        if hasattr(self, "live_log"):
            self._append_live_log(line)

    def _append_live_log(self, line):
        self.live_log.configure(state="normal")
        self.live_log.insert("end", line + "\n")
        self.live_log.see("end")
        self.live_log.configure(state="disabled")

    def _event(self, description: str):
        append_jsonl(EVENT_FILE, {"timestamp_utc": now_iso(),
                                  "device_id": "ESP32-VIRTUAL-01", "event": description})
        self.show_log_line(description)

    def _set_power_ui(self):
        if self.rebooting:
            value, color = "● REINICIANDO", "#F5BE66"
        elif self.powered:
            value, color = "● ENCENDIDO", TEAL
        else:
            value, color = "● APAGADO", RED
        self.power_label.configure(text=value, text_color=color)
        self.power_btn.configure(text="Apagar" if self.powered else "Encender",
                                  state="disabled" if self.rebooting else "normal")
        self.reboot_btn.configure(state="normal" if self.powered and not self.rebooting else "disabled")
        self.pause_btn.configure(state="normal" if self.powered and not self.rebooting else "disabled",
                                  text="Reanudar" if self.paused else "Pausar")

    def _boot(self):
        self.powered = True
        self.rebooting = False
        self.paused = False
        self.boot_id = str(uuid.uuid4())[:8]
        self.boot_started = time.monotonic()
        self.last_sample = 0
        self.sequence = 0
        self._set_power_ui()
        self._event("ESP32 virtual iniciado; boot_id=" + self.boot_id)

    def _toggle_power(self):
        if self.powered:
            self.powered = False
            self.paused = False
            self.temp_label.configure(text="-- °C")
            self.hum_label.configure(text="-- %")
            self._set_power_ui()
            self._event("ESP32 virtual APAGADO: no se generan nuevas lecturas")
        else:
            self._boot()

    def _reboot(self):
        if not self.powered or self.rebooting:
            return
        self.powered = False
        self.rebooting = True
        self._set_power_ui()
        self._event("Reinicio solicitado: deteniendo lecturas por 1.5 s")
        self.after(1500, self._boot)

    def _toggle_pause(self):
        if self.powered and not self.rebooting:
            self.paused = not self.paused
            self._set_power_ui()
            self._event("Telemetría pausada" if self.paused else "Telemetría reanudada")

    def _manual_sample(self):
        if not self.powered or self.rebooting:
            messagebox.showinfo("ESP32 apagado", "Enciende primero el ESP32 virtual.")
            return
        self._take_sample()

    def _tick(self):
        try:
            if self.powered:
                uptime = time.monotonic() - self.boot_started
                self.uptime_label.configure(text=f"Uptime: {int(uptime)} s   |   Sesión: {self.boot_id}")
                if not self.paused and time.monotonic() - self.last_sample >= int(self.interval.get()):
                    self._take_sample()
            elif not self.rebooting:
                self.uptime_label.configure(text="Uptime: 0 s   |   Sesión: -")
        finally:
            self.after(250, self._tick)

    def _take_sample(self):
        self.last_sample = time.monotonic()
        self.sequence += 1
        payload = make_sample(self.sequence, self.boot_id,
                              time.monotonic() - self.boot_started,
                              self.mode.get(), self.temp_slider.get(), self.hum_slider.get())
        payload["host_ethernet_ip"] = ipv4_for("Ethernet", CONFIG["ethernet_adapter"])
        self.last_data = payload
        append_jsonl(TELEMETRY_FILE, payload)
        self.sample_count += 1
        if payload["sensor_error"]:
            self.temp_label.configure(text="ERROR")
            self.hum_label.configure(text="ERROR")
            self._event("Falla de sensor simulada " + payload["sensor_error"])
        else:
            self.temp_label.configure(text=f"{payload['temperature_c']:.1f} °C")
            self.hum_label.configure(text=f"{payload['humidity_pct']:.0f} %")
        if self.mqtt_connected and self.mqtt_client:
            # ThingsBoard acepta parámetros extras dentro de telemetría JSON.
            info = self.mqtt_client.publish(self.topic_input.get().strip(),
                                            json.dumps(payload, ensure_ascii=False), qos=1)
            if info.rc != mqtt.MQTT_ERR_SUCCESS:
                self._event(f"Error al poner en cola MQTT: {info.rc}")
        self.count_label.configure(text=f"Generadas: {self.sample_count}    |    Confirmadas por MQTT: {self.mqtt_acked}")
        self.show_log_line(f"Muestra #{self.sequence} guardada en JSONL" +
                           (" y enviada a MQTT" if self.mqtt_connected else " (solo local)"))

    def _target_changed(self, selected):
        if self.mqtt_client:
            self._disconnect_mqtt()
        local = selected.startswith("Broker")
        defaults = (CONFIG["broker_host"], str(CONFIG["broker_port"]), CONFIG["mqtt_topic"]) if local else (
            CONFIG["thingsboard_host"], str(CONFIG["thingsboard_port"]), CONFIG["thingsboard_topic"])
        for widget, value in zip((self.host_input, self.port_input, self.topic_input), defaults):
            widget.delete(0, "end")
            widget.insert(0, value)
        self._event("Destino MQTT seleccionado: " + selected)

    def _toggle_mqtt(self):
        if self.mqtt_client:
            self._disconnect_mqtt()
            return
        host = self.host_input.get().strip()
        topic = self.topic_input.get().strip()
        try:
            port = int(self.port_input.get().strip())
            assert 1 <= port <= 65535
        except (ValueError, AssertionError):
            messagebox.showerror("Puerto inválido", "Indica un puerto entre 1 y 65535.")
            return
        if not host or not topic or "#" in topic or "+" in topic:
            messagebox.showerror("Datos MQTT", "Indica host y un topic de publicación válido.")
            return
        is_cloud = self.target.get().startswith("ThingsBoard")
        token = self.token_input.get().strip()
        if is_cloud and not token:
            messagebox.showerror("Token necesario", "Coloca el token del dispositivo de ThingsBoard.")
            return
        if is_cloud and port != 8883:
            messagebox.showwarning("TLS", "Para este laboratorio, ThingsBoard Cloud requiere el puerto 8883.")
            return
        self.active_mqtt_generation += 1
        gen = self.active_mqtt_generation
        try:
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                 client_id=f"esp32-virtual-{uuid.uuid4().hex[:10]}",
                                 reconnect_on_failure=True)
            if is_cloud:
                client.username_pw_set(token)
                client.tls_set_context(ssl.create_default_context())
            def on_connect(c, userdata, flags, reason_code, properties):
                self.messages.put((gen, "connected", not reason_code.is_failure,
                                   str(reason_code)))
            def on_disconnect(c, userdata, disconnect_flags, reason_code, properties):
                self.messages.put((gen, "disconnected", str(reason_code)))
            def on_connect_fail(c, userdata):
                self.messages.put((gen, "failure", "No se pudo alcanzar el servidor."))
            def on_publish(c, userdata, mid, reason_code, properties):
                if not reason_code.is_failure:
                    self.messages.put((gen, "acked", mid))
            client.on_connect = on_connect
            client.on_disconnect = on_disconnect
            client.on_connect_fail = on_connect_fail
            client.on_publish = on_publish
            client.connect_async(host, port, keepalive=60)
            self.mqtt_client = client
            client.loop_start()
            self.mqtt_label.configure(text="Conectando...", text_color="#F5BE66")
            self.mqtt_btn.configure(text="Desconectar")
            self._event(f"Intento de conexión MQTT: {host}:{port} " + ("TLS" if is_cloud else "LAN"))
        except Exception as exc:
            self.mqtt_client = None
            self.mqtt_label.configure(text="Error", text_color=RED)
            messagebox.showerror("Error de conexión MQTT", str(exc))

    def _disconnect_mqtt(self):
        self.active_mqtt_generation += 1
        client, self.mqtt_client = self.mqtt_client, None
        self.mqtt_connected = False
        self.mqtt_btn.configure(text="Conectar MQTT")
        self.mqtt_label.configure(text="Sin conexión", text_color=RED)
        if client:
            try:
                client.disconnect()
                client.loop_stop()
            except Exception:
                pass
        self._event("MQTT desconectado por el operador")

    def _handle_mqtt_messages(self):
        processed = 0
        while processed < 35:
            try:
                gen, kind, *data = self.messages.get_nowait()
            except queue.Empty:
                break
            processed += 1
            if gen != self.active_mqtt_generation:
                continue
            if kind == "connected":
                ok, detail = data
                self.mqtt_connected = bool(ok)
                self.mqtt_label.configure(text="Conectado" if ok else "Rechazado: " + detail,
                                          text_color=TEAL if ok else RED)
                self._event("MQTT conectado" if ok else "MQTT rechazado: " + detail)
            elif kind == "disconnected":
                self.mqtt_connected = False
                self.mqtt_label.configure(text="Reconectando...", text_color="#F5BE66")
                self._event("MQTT perdió conexión: " + data[0])
            elif kind == "failure":
                self.mqtt_label.configure(text="Reintentando...", text_color="#F5BE66")
            elif kind == "acked":
                self.mqtt_acked += 1
                self.count_label.configure(text=f"Generadas: {self.sample_count}    |    Confirmadas por MQTT: {self.mqtt_acked}")
        self.after(150, self._handle_mqtt_messages)

    def _refresh_network(self):
        eth, wifi = ipv4_for("Ethernet", CONFIG["ethernet_adapter"]), ipv4_for("Wi-Fi")
        self.eth_ip_label.configure(text=f"Ethernet ({CONFIG['ethernet_adapter'] or 'automático'}): {eth}")
        self.wifi_ip_label.configure(text=f"Wi-Fi:       {wifi}")
        lines = [f"{n['type']:8} {'ACTIVO' if n['up'] else 'INACTIVO':8} {n['ip']:15} {n['name']}"
                 for n in network_interfaces()]
        self.ip_details.configure(state="normal")
        self.ip_details.delete("1.0", "end")
        self.ip_details.insert("end", "\n".join(lines) or "No se encontraron adaptadores IPv4 activos.")
        self.ip_details.configure(state="disabled")
        self.footer.configure(text=f"IP del host Ethernet configurado: {eth}    |    Wi-Fi: {wifi}    |    MQTT: {'Conectado' if self.mqtt_connected else 'Sin conexión'}")
        self.after(5000, self._refresh_network)

    def _export(self):
        try:
            j, c, h, n = export_evidence()
            self.export_message.configure(state="normal")
            self.export_message.insert("end", f"\n{n} lecturas exportadas:\n{j}\n{c}\n{h}\n")
            self.export_message.see("end")
            self.export_message.configure(state="disabled")
            self._event(f"Evidencia exportada: {n} registros")
            messagebox.showinfo("Evidencia exportada", f"Se exportaron {n} registros a la carpeta evidencias.")
        except Exception as exc:
            messagebox.showerror("Exportación fallida", str(exc))

    def _close(self):
        if self.mqtt_client:
            self._disconnect_mqtt()
        self.destroy()


if __name__ == "__main__":
    ESP32App().mainloop()