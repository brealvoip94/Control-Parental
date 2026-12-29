"""Interfaz gráfica (Tkinter) protegida por contraseña maestra."""

import threading
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import database as db
from enforcer import ParentalEnforcer, apply_hosts_blocklist


class ParentalControlApp:
    def __init__(self, root: tk.Tk, dry_run: bool = False) -> None:
        self.root = root
        self.root.title("Control Parental MVP — Panel de Administración")
        self.root.geometry("760x520")
        self.dry_run = dry_run
        self.enforcer = ParentalEnforcer(dry_run=dry_run, on_event=self._append_status)
        self.monitor_thread = None

        self._build_ui()
        self.refresh_rules()
        self.refresh_reports()
        self.load_settings()

    def _build_ui(self) -> None:
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=(10, 4))

        self.tab_rules = ttk.Frame(notebook)
        self.tab_schedule = ttk.Frame(notebook)
        self.tab_reports = ttk.Frame(notebook)
        self.tab_settings = ttk.Frame(notebook)

        notebook.add(self.tab_rules, text="Reglas (Apps y Web)")
        notebook.add(self.tab_schedule, text="Horarios y Tiempo")
        notebook.add(self.tab_reports, text="Reportes")
        notebook.add(self.tab_settings, text="Configuración")

        self._build_rules_tab()
        self._build_schedule_tab()
        self._build_reports_tab()
        self._build_settings_tab()

        # Barra inferior de control del monitor
        bottom = ttk.Frame(self.root)
        bottom.pack(fill=tk.X, padx=10, pady=(2, 10))
        self.btn_toggle_monitor = ttk.Button(
            bottom, text="Iniciar monitor", command=self.toggle_monitor
        )
        self.btn_toggle_monitor.pack(side=tk.LEFT)
        self.status_var = tk.StringVar(
            value=f"Listo ({'simulación' if self.dry_run else 'activo'})."
        )
        ttk.Label(bottom, textvariable=self.status_var).pack(side=tk.LEFT, padx=12)

    def _build_rules_tab(self) -> None:
        form = ttk.LabelFrame(self.tab_rules, text="Agregar o actualizar regla")
        form.pack(fill=tk.X, padx=10, pady=8)

        ttk.Label(form, text="Objetivo (ej. robloxplayerbeta.exe o facebook.com):").grid(
            row=0, column=0, padx=6, pady=6, sticky=tk.W
        )
        self.entry_target = ttk.Entry(form, width=28)
        self.entry_target.grid(row=0, column=1, padx=6, pady=6)

        ttk.Label(form, text="Tipo:").grid(row=0, column=2, padx=6, pady=6)
        self.combo_type = ttk.Combobox(
            form, values=["app", "domain"], width=8, state="readonly"
        )
        self.combo_type.set("app")
        self.combo_type.grid(row=0, column=3, padx=6, pady=6)

        ttk.Label(form, text="Modo:").grid(row=1, column=0, padx=6, pady=6, sticky=tk.W)
        self.combo_mode = ttk.Combobox(
            form, values=["block", "limit", "allow"], width=10, state="readonly"
        )
        self.combo_mode.set("block")
        self.combo_mode.grid(row=1, column=1, padx=6, pady=6, sticky=tk.W)

        ttk.Label(form, text="Límite diario (min):").grid(row=1, column=2, padx=6, pady=6)
        self.entry_limit = ttk.Entry(form, width=8)
        self.entry_limit.insert(0, "60")
        self.entry_limit.grid(row=1, column=3, padx=6, pady=6)

        ttk.Button(form, text="Guardar regla", command=self.save_rule).grid(
            row=1, column=4, padx=8, pady=6
        )

        # Tabla de reglas
        cols = ("id", "target", "type", "mode", "limit")
        self.tree_rules = ttk.Treeview(
            self.tab_rules, columns=cols, show="headings", height=12
        )
        for col, title, width in [
            ("id", "ID", 50),
            ("target", "Objetivo", 280),
            ("type", "Tipo", 90),
            ("mode", "Modo", 90),
            ("limit", "Límite (min)", 110),
        ]:
            self.tree_rules.heading(col, text=title)
            self.tree_rules.column(col, width=width)
        self.tree_rules.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

        btns = ttk.Frame(self.tab_rules)
        btns.pack(fill=tk.X, padx=10, pady=6)
        ttk.Button(btns, text="Eliminar seleccionada", command=self.remove_rule).pack(
            side=tk.LEFT
        )
        ttk.Button(
            btns,
            text="Aplicar bloqueo web (hosts)",
            command=self.sync_hosts,
        ).pack(side=tk.RIGHT)

    def _build_schedule_tab(self) -> None:
        box = ttk.LabelFrame(self.tab_schedule, text="Límites diarios de pantalla")
        box.pack(fill=tk.X, padx=12, pady=12)

        ttk.Label(box, text="Límite diario de PC (minutos):").grid(
            row=0, column=0, padx=8, pady=8, sticky=tk.W
        )
        self.entry_pc_limit = ttk.Entry(box, width=12)
        self.entry_pc_limit.grid(row=0, column=1, padx=8, pady=8, sticky=tk.W)

        ttk.Label(box, text="Hora inicio permitida (0–23):").grid(
            row=1, column=0, padx=8, pady=8, sticky=tk.W
        )
        self.entry_start_h = ttk.Entry(box, width=12)
        self.entry_start_h.grid(row=1, column=1, padx=8, pady=8, sticky=tk.W)

        ttk.Label(box, text="Hora fin permitida (0–23):").grid(
            row=2, column=0, padx=8, pady=8, sticky=tk.W
        )
        self.entry_end_h = ttk.Entry(box, width=12)
        self.entry_end_h.grid(row=2, column=1, padx=8, pady=8, sticky=tk.W)

        ttk.Label(box, text="Acción al vencer el tiempo:").grid(
            row=3, column=0, padx=8, pady=8, sticky=tk.W
        )
        self.combo_action = ttk.Combobox(
            box, values=["warn", "logout", "shutdown"], width=12, state="readonly"
        )
        self.combo_action.grid(row=3, column=1, padx=8, pady=8, sticky=tk.W)

        ttk.Button(box, text="Guardar horarios", command=self.save_schedule).grid(
            row=4, column=0, columnspan=2, pady=12
        )

    def _build_reports_tab(self) -> None:
        cols = ("time", "category", "item", "duration", "action")
        self.tree_logs = ttk.Treeview(
            self.tab_reports, columns=cols, show="headings", height=16
        )
        for col, title, width in [
            ("time", "Fecha/Hora", 140),
            ("category", "Categoría", 90),
            ("item", "Elemento", 150),
            ("duration", "Seg.", 60),
            ("action", "Acción", 260),
        ]:
            self.tree_logs.heading(col, text=title)
            self.tree_logs.column(col, width=width)
        self.tree_logs.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)

        ttk.Button(
            self.tab_reports, text="Actualizar reporte", command=self.refresh_reports
        ).pack(pady=6)

    def _build_settings_tab(self) -> None:
        box = ttk.LabelFrame(self.tab_settings, text="Seguridad")
        box.pack(fill=tk.X, padx=12, pady=12)

        ttk.Label(box, text="Nueva contraseña maestra:").grid(
            row=0, column=0, padx=8, pady=8, sticky=tk.W
        )
        self.entry_new_pw = ttk.Entry(box, show="*", width=24)
        self.entry_new_pw.grid(row=0, column=1, padx=8, pady=8)

        ttk.Button(box, text="Cambiar contraseña", command=self.change_password).grid(
            row=1, column=0, columnspan=2, pady=10
        )

        note = (
            "Nota: Para bloquear sitios en el archivo hosts o cerrar procesos de otro usuario\n"
            "en Windows, ejecuta este programa desde una cuenta Administrador.\n"
            "Contraseña inicial por defecto: admin123"
        )
        ttk.Label(self.tab_settings, text=note, foreground="#444").pack(
            padx=12, pady=12, anchor=tk.W
        )

    def _append_status(self, message: str) -> None:
        self.root.after(0, lambda: self.status_var.set(message))

    def refresh_rules(self) -> None:
        for row in self.tree_rules.get_children():
            self.tree_rules.delete(row)
        for r in db.list_rules():
            self.tree_rules.insert(
                "",
                tk.END,
                values=(
                    r["id"],
                    r["target"],
                    r["rule_type"],
                    r["mode"],
                    r["daily_limit_minutes"],
                ),
            )

    def save_rule(self) -> None:
        target = self.entry_target.get().strip()
        if not target:
            messagebox.showwarning("Dato faltante", "Ingresa una app o dominio.")
            return
        try:
            limit_min = int(self.entry_limit.get().strip() or "0")
        except ValueError:
            messagebox.showwarning("Valor inválido", "El límite debe ser un número entero.")
            return
        db.upsert_rule(target, self.combo_type.get(), self.combo_mode.get(), limit_min)
        self.entry_target.delete(0, tk.END)
        self.refresh_rules()
        self.status_var.set(f"Regla guardada para {target}.")

    def remove_rule(self) -> None:
        selected = self.tree_rules.selection()
        if not selected:
            return
        rule_id = int(self.tree_rules.item(selected[0])["values"][0])
        db.delete_rule(rule_id)
        self.refresh_rules()
        self.status_var.set("Regla eliminada.")

    def sync_hosts(self) -> None:
        ok, msg = apply_hosts_blocklist(dry_run=self.dry_run)
        if ok:
            messagebox.showinfo("Bloqueo web", msg)
        else:
            messagebox.showerror("Error", msg)
        self.status_var.set(msg)

    def load_settings(self) -> None:
        self.entry_pc_limit.delete(0, tk.END)
        self.entry_pc_limit.insert(0, db.get_setting("daily_pc_limit_minutes", "180"))
        self.entry_start_h.delete(0, tk.END)
        self.entry_start_h.insert(0, db.get_setting("allowed_start_hour", "7"))
        self.entry_end_h.delete(0, tk.END)
        self.entry_end_h.insert(0, db.get_setting("allowed_end_hour", "21"))
        self.combo_action.set(db.get_setting("on_limit_action", "warn"))

    def save_schedule(self) -> None:
        try:
            pc_limit = max(0, int(self.entry_pc_limit.get().strip()))
            start_h = int(self.entry_start_h.get().strip())
            end_h = int(self.entry_end_h.get().strip())
            if not (0 <= start_h <= 23 and 0 <= end_h <= 23):
                raise ValueError("Horas fuera de rango.")
        except ValueError:
            messagebox.showwarning(
                "Valor inválido", "Revisa que los minutos y horas (0–23) sean válidos."
            )
            return
        db.set_setting("daily_pc_limit_minutes", str(pc_limit))
        db.set_setting("allowed_start_hour", str(start_h))
        db.set_setting("allowed_end_hour", str(end_h))
        db.set_setting("on_limit_action", self.combo_action.get())
        messagebox.showinfo("Guardado", "Horarios y límites actualizados.")

    def refresh_reports(self) -> None:
        for row in self.tree_logs.get_children():
            self.tree_logs.delete(row)
        for r in db.get_recent_logs(100):
            self.tree_logs.insert(
                "",
                tk.END,
                values=(
                    r["timestamp"],
                    r["category"],
                    r["item"],
                    r["duration_seconds"],
                    r["action_taken"],
                ),
            )

    def change_password(self) -> None:
        new_pw = self.entry_new_pw.get()
        if len(new_pw) < 6:
            messagebox.showwarning("Contraseña débil", "Usa al menos 6 caracteres.")
            return
        db.update_password(new_pw)
        self.entry_new_pw.delete(0, tk.END)
        messagebox.showinfo("Actualizado", "Contraseña maestra cambiada.")

    def toggle_monitor(self) -> None:
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.enforcer.stop()
            self.btn_toggle_monitor.config(text="Iniciar monitor")
        else:
            self.monitor_thread = threading.Thread(
                target=self.enforcer.run_forever, daemon=True
            )
            self.monitor_thread.start()
            self.btn_toggle_monitor.config(text="Detener monitor")


def launch_gui(dry_run: bool = False) -> None:
    root = tk.Tk()
    root.withdraw()

    stored_hash = db.get_setting("password_hash")
    pw = simpledialog.askstring(
        "Acceso protegido",
        "Ingresa la contraseña maestra (por defecto: admin123):",
        show="*",
        parent=root,
    )
    if pw is None or not db.verify_password(pw, stored_hash):
        messagebox.showerror("Acceso denegado", "Contraseña incorrecta.", parent=root)
        root.destroy()
        return

    root.deiconify()
    ParentalControlApp(root, dry_run=dry_run)
    root.mainloop()
