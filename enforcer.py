"""Motor de vigilancia y cumplimiento de reglas (apps, tiempo y hosts)."""

import os
import platform
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

import database as db

try:
    import psutil
except ImportError:
    psutil = None

HOSTS_BEGIN = "# BEGIN PARENTAL_CONTROL_MVP"
HOSTS_END = "# END PARENTAL_CONTROL_MVP"


def get_hosts_path() -> Path:
    if platform.system() == "Windows":
        windir = os.environ.get("WINDIR", r"C:\Windows")
        return Path(windir) / "System32" / "drivers" / "etc" / "hosts"
    return Path("/etc/hosts")


def apply_hosts_blocklist(dry_run: bool = False) -> tuple[bool, str]:
    """Actualiza de forma reversible la sección gestionada del archivo hosts."""
    domain_rules = [
        r for r in db.list_rules("domain") if r["mode"] == "block"
    ]
    lines_to_add = [HOSTS_BEGIN]
    for rule in domain_rules:
        domain = rule["target"].strip().lower()
        if domain.startswith("www."):
            domain = domain[4:]
        lines_to_add.append(f"127.0.0.1 {domain}")
        lines_to_add.append(f"127.0.0.1 www.{domain}")
    lines_to_add.append(HOSTS_END)
    block_text = "\n".join(lines_to_add) + "\n"

    if dry_run:
        return True, f"[DRY-RUN] Se aplicarían {len(domain_rules)} dominio(s) al archivo hosts."

    hosts_path = get_hosts_path()
    try:
        backup_path = hosts_path.with_suffix(".parental.bak")
        if not backup_path.exists() and hosts_path.exists():
            shutil.copy2(hosts_path, backup_path)

        content = hosts_path.read_text(encoding="utf-8", errors="ignore")
        if HOSTS_BEGIN in content and HOSTS_END in content:
            start = content.index(HOSTS_BEGIN)
            end = content.index(HOSTS_END) + len(HOSTS_END)
            updated = content[:start].rstrip() + "\n\n" + block_text + content[end:].lstrip()
        else:
            updated = content.rstrip() + "\n\n" + block_text

        hosts_path.write_text(updated, encoding="utf-8")
        return True, f"Archivo hosts actualizado ({len(domain_rules)} dominio(s) bloqueado(s))."
    except PermissionError:
        return False, "Permiso denegado. Ejecuta como Administrador para modificar el archivo hosts."
    except Exception as exc:
        return False, f"Error actualizando hosts: {exc}"


def is_within_allowed_hours(now: Optional[datetime] = None) -> bool:
    now = now or datetime.now()
    start_h = int(db.get_setting("allowed_start_hour", "7"))
    end_h = int(db.get_setting("allowed_end_hour", "21"))
    if start_h <= end_h:
        return start_h <= now.hour < end_h
    return now.hour >= start_h or now.hour < end_h


def trigger_limit_action(reason: str, dry_run: bool = False) -> str:
    action = db.get_setting("on_limit_action", "warn")
    if dry_run or action == "warn":
        return f"Aviso: {reason}"

    if platform.system() == "Windows":
        if action == "logout":
            subprocess.Popen(["shutdown", "/l"])
            return f"Cierre de sesión iniciado: {reason}"
        if action == "shutdown":
            subprocess.Popen(["shutdown", "/s", "/t", "60", "/c", reason])
            return f"Apagado programado en 60s: {reason}"
    return f"Aviso (acción '{action}' no ejecutada en este SO): {reason}"


class ParentalEnforcer:
    """Ciclo de supervisión periódica de procesos y límites de tiempo."""

    def __init__(
        self,
        dry_run: bool = False,
        on_event: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.dry_run = dry_run
        self.on_event = on_event or (lambda msg: print(f"[{datetime.now():%H:%M:%S}] {msg}"))
        self._running = False

    def stop(self) -> None:
        self._running = False

    def check_once(self, interval_seconds: int) -> None:
        # 1. Validar horario permitido
        if not is_within_allowed_hours():
            msg = trigger_limit_action("Fuera del horario permitido.", self.dry_run)
            db.log_activity("schedule", "pc", 0, msg)
            self.on_event(msg)
            return

        # 2. Registrar tiempo de uso del equipo y validar cuota diaria
        db.log_activity("pc", "session", interval_seconds, "")
        pc_limit_min = int(db.get_setting("daily_pc_limit_minutes", "180"))
        pc_used_min = db.get_today_usage_seconds("pc", "session") / 60.0
        if pc_limit_min > 0 and pc_used_min >= pc_limit_min:
            msg = trigger_limit_action(
                f"Límite diario de pantalla alcanzado ({pc_limit_min} min).",
                self.dry_run,
            )
            db.log_activity("schedule", "pc_limit", 0, msg)
            self.on_event(msg)
            return

        # 3. Revisar aplicaciones activas
        if psutil is None:
            self.on_event("psutil no instalado: monitoreo de procesos omitido.")
            return

        app_rules = {r["target"].lower(): r for r in db.list_rules("app")}
        if not app_rules:
            return

        seen_today = set()
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                name = (proc.info["name"] or "").lower()
                if not name or name not in app_rules:
                    continue
                rule = app_rules[name]
                mode = rule["mode"]

                if mode == "block":
                    action = f"{'[DRY-RUN] ' if self.dry_run else ''}Bloqueada: {name}"
                    if not self.dry_run:
                        proc.terminate()
                    db.log_activity("app", name, 0, action)
                    self.on_event(action)
                elif mode == "limit":
                    if name not in seen_today:
                        db.log_activity("app", name, interval_seconds, "")
                        seen_today.add(name)
                    used_min = db.get_today_usage_seconds("app", name) / 60.0
                    limit_min = int(rule["daily_limit_minutes"] or 0)
                    if limit_min > 0 and used_min >= limit_min:
                        action = (
                            f"{'[DRY-RUN] ' if self.dry_run else ''}"
                            f"Cuota agotada ({limit_min} min): {name}"
                        )
                        if not self.dry_run:
                            proc.terminate()
                        db.log_activity("app", name, 0, action)
                        self.on_event(action)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

    def run_forever(self) -> None:
        self._running = True
        self.on_event(
            f"Monitor iniciado ({'modo simulación' if self.dry_run else 'modo activo'})."
        )
        while self._running:
            interval = max(2, int(db.get_setting("monitor_interval_seconds", "5")))
            self.check_once(interval)
            for _ in range(interval):
                if not self._running:
                    break
                time.sleep(1)
        self.on_event("Monitor detenido.")
