"""Inyección de anomalías sintéticas (verdad de referencia #1 del benchmark).

Se inyectan documentos nuevos en una COPIA de la capa limpia (nunca se toca el dato original). Cada tipo
imita un riesgo que Auditoría describió o que es estándar en pruebas de journal entries (ISA 240 / NIA 240):

| tipo | qué se inyecta | por qué es riesgoso |
|---|---|---|
| combinacion_prohibida | asiento manual que junta dos grupos que el socio prohíbe (R1–R5) | flujo contrario a la norma |
| usuario_fuera_de_area | asiento típico del área A capturado por un usuario del área B que nunca lo había hecho | falta de segregación de funciones |
| manual_fin_de_semana | asiento manual movido a sábado o domingo | captura fuera de horario, sin supervisión |
| usuario_baja | asientos de un usuario después de su fecha de baja (la baja se simula en el catálogo) | acceso no revocado |
| monto_redondo_atipico | asiento manual con monto redondo ≥ 5× la mediana de su combinación | estimaciones o montos inventados |
| rezago_extremo | asiento creado 45–120 días después de su fecha contable | registro retroactivo / manipulación de cierre |
| combinacion_nunca_vista | asiento con dos cuentas que jamás aparecen juntas (y que NO cubre ninguna regla) | transacción fuera de cualquier ciclo |

Las plantillas se toman de documentos reales de usuarios tipo Persona para que montos, fechas, sociedades y
monedas sean realistas. Los documentos de casos conocidos nunca se usan como plantilla.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .config import PARAMS

TIPOS = ["combinacion_prohibida", "usuario_fuera_de_area", "manual_fin_de_semana", "usuario_baja",
         "monto_redondo_atipico", "rezago_extremo", "combinacion_nunca_vista"]

# Pares de grupos que el socio prohíbe (lado cargo, lado abono) en la dirección más realista.
PARES_PROHIBIDOS = [
    ("EFECTIVO", "INGRESOS"),          # R1: depósito directo a ingreso
    ("GASTOS", "EFECTIVO"),            # R2: pago de gasto directo de caja/banco
    ("GASTOS", "ACTIVOS"),             # R3: baja de activo contra gasto
    ("PASIVOS_PROV", "INGRESOS"),      # R4: cancelación de pasivo/provisión contra ingreso
    ("ACTIVOS", "PROVISIONES"),        # R5: inflar activo contra provisión
]
GRUPOS_REGLA = {"EFECTIVO": {"EFECTIVO"}, "INGRESOS": {"INGRESOS"}, "GASTOS": {"GASTOS"},
                "ACTIVOS": {"CLIENTES", "INVENTARIOS", "ACTIVO_FIJO"}, "PASIVOS_PROV": {"PASIVOS", "PROVISIONES"},
                "PROVISIONES": {"PROVISIONES"}}
_PROHIBIDOS_SIN_ORDEN = {frozenset({a, b}) for a, b in [("EFECTIVO", "INGRESOS"), ("EFECTIVO", "GASTOS")]} | {
    frozenset({x, "GASTOS"}) for x in GRUPOS_REGLA["ACTIVOS"]} | {
    frozenset({x, "INGRESOS"}) for x in GRUPOS_REGLA["PASIVOS_PROV"]} | {
    frozenset({x, "PROVISIONES"}) for x in GRUPOS_REGLA["ACTIVOS"]}


@dataclass
class Inyeccion:
    clean: dict                      # copia de la capa limpia con los documentos inyectados
    etiquetas: pd.DataFrame          # doc_id, tipo_anomalia, semilla, detalle
    excluir: set = field(default_factory=set)   # doc_id reales que quedan ambiguos y se excluyen de la evaluación


def _recompute(l: pd.DataFrame) -> pd.DataFrame:
    l = l.copy()
    l["cargo_mxn"] = np.where(l.dh == "S", l.importe_mxn, 0.0)
    l["abono_mxn"] = np.where(l.dh == "H", -l.importe_mxn, 0.0)
    l["importe_mo"] = (l.importe_mxn / l.tc_aplicado).round(2)
    l["periodo"] = l.fecha_contable.dt.month.astype("Int64")
    return l


class _Injector:
    def __init__(self, clean: dict, master: dict, seed: int, n_per_type: int, exclude_docs: set):
        self.rng = np.random.default_rng(seed)
        self.seed = seed
        self.n = n_per_type
        self.clean = clean
        self.ln_clean = clean["lineas"]
        self.ln_idx = self.ln_clean.set_index("doc_id", drop=False)
        d = master["documentos"]
        self.doc = d
        self.cuentas = master["cuentas"].set_index("cuenta")
        self.used = master["lineas"].cuenta.unique()
        self.usuarios = clean["usuarios"].set_index("usuario")
        persona = d[(d.tipo_usuario == "Persona") & ~d.doc_id.isin(exclude_docs)]
        self.plantillas = persona[persona.captura_manual & (persona.n_lineas == 2) & ~persona.fin_semana &
                                  (persona.rezago_dias <= PARAMS.rezago_max_dias) & ~persona.importe_redondo]
        self.persona = persona
        self.new_lines: list[pd.DataFrame] = []
        self.labels: list[dict] = []
        self.excluir: set = set()
        self.counter = 0

    # -- utilidades -------------------------------------------------------------------------
    def _new_id(self, cia: str, anio) -> tuple[str, str]:
        self.counter += 1
        num = f"9{self.seed:02d}{self.counter:05d}"
        return f"{cia}-{anio}-{num}", num

    def _clone(self, doc_id: str) -> pd.DataFrame:
        l = self.ln_idx.loc[[doc_id]].reset_index(drop=True).copy()
        new_id, num = self._new_id(l.sociedad.iloc[0], l.anio.iloc[0])
        l["doc_id"], l["num_doc"] = new_id, num
        return l

    def _emit(self, l: pd.DataFrame, tipo: str, detalle: str) -> None:
        l = _recompute(l)
        self.new_lines.append(l)
        self.labels.append({"doc_id": l.doc_id.iloc[0], "tipo_anomalia": tipo, "semilla": self.seed, "detalle": detalle})

    def _accounts(self, grupos: set, excl_compl=True) -> list[str]:
        c = self.cuentas.loc[self.used]
        m = c.grupo_analisis.isin(grupos) & ~c.es_iva_trasladado.astype(bool) & ~c.es_iva_acreditable.astype(bool)
        if excl_compl:
            m &= ~c.es_complementaria.astype(bool)
        return list(c[m].index)

    def _pick(self, df: pd.DataFrame, k: int = 1) -> pd.DataFrame:
        return df.iloc[self.rng.choice(len(df), size=k, replace=len(df) < k)]

    def _two_line(self, tpl_id: str, cuenta_cargo: str, cuenta_abono: str) -> pd.DataFrame:
        l = self._clone(tpl_id).sort_values("num_linea")
        amt = float(l.importe_mxn.abs().max())
        l["dh"] = ["S", "H"]
        l["cuenta"] = [cuenta_cargo, cuenta_abono]
        l["cuenta_desc_registro"] = [self.cuentas.at[cuenta_cargo, "cuenta_desc"], self.cuentas.at[cuenta_abono, "cuenta_desc"]]
        l["importe_mxn"] = [amt, -amt]
        return l

    # -- tipos ---------------------------------------------------------------------------------
    def combinacion_prohibida(self):
        for i in range(self.n):
            g_c, g_a = PARES_PROHIBIDOS[i % len(PARES_PROHIBIDOS)]
            a = self.rng.choice(self._accounts(GRUPOS_REGLA[g_c]))
            b = self.rng.choice(self._accounts(GRUPOS_REGLA[g_a]))
            tpl = self._pick(self.plantillas).doc_id.iloc[0]
            self._emit(self._two_line(tpl, a, b), "combinacion_prohibida", f"{g_c} (cargo) vs {g_a} (abono)")

    def usuario_fuera_de_area(self):
        d = self.persona
        used_combo = set(zip(d.usuario, d.combinacion))
        users = d.drop_duplicates("usuario")[["usuario", "area", "sociedad"]]
        made = 0
        tries = 0
        while made < self.n and tries < 50 * self.n:
            tries += 1
            src = self._pick(d).iloc[0]
            cands = users[(users.sociedad == src.sociedad) & (users.area != src.area)]
            cands = cands[[(u, src.combinacion) not in used_combo for u in cands.usuario]]
            if cands.empty:
                continue
            tgt = cands.iloc[self.rng.integers(len(cands))]
            l = self._clone(src.doc_id)
            l["usuario"] = tgt.usuario
            l["usuario_pos_registro"] = self.usuarios.at[tgt.usuario, "usuario_pos"]
            self._emit(l, "usuario_fuera_de_area", f"{src.area} → {tgt.area}")
            made += 1

    def manual_fin_de_semana(self):
        for _ in range(self.n):
            src = self._pick(self.plantillas).iloc[0]
            l = self._clone(src.doc_id)
            fc = src.fecha_contable
            days = pd.date_range(fc.replace(day=1), fc + pd.offsets.MonthEnd(0))
            wk = days[days.weekday >= 5]
            new = wk[self.rng.integers(len(wk))]
            lag = l.fecha_creacion.iloc[0] - l.fecha_contable.iloc[0]
            l["fecha_contable"], l["fecha_creacion"] = new, new + lag
            self._emit(l, "manual_fin_de_semana", str(new.date()))

    def usuario_baja(self):
        d = self.persona
        cnt = d.usuario.value_counts()
        elegibles = cnt[cnt >= 30].index.tolist()
        users = self.rng.choice(elegibles, size=min(3, len(elegibles)), replace=False)
        per_user = int(np.ceil(self.n / len(users)))
        made = 0
        usuarios = self.clean["usuarios"]
        for u in users:
            fecha_baja = pd.Timestamp("2026-06-01") + pd.Timedelta(days=int(self.rng.integers(0, 92)))
            usuarios.loc[usuarios.usuario == u, ["fecha_baja", "estatus"]] = [fecha_baja, "Baja"]
            # Documentos reales del usuario posteriores a la baja simulada quedan ambiguos: se excluyen.
            self.excluir |= set(self.doc[(self.doc.usuario == u) & (self.doc.fecha_creacion > fecha_baja)].doc_id)
            mine = d[d.usuario == u]
            for _ in range(per_user):
                if made >= self.n:
                    break
                src = self._pick(mine).iloc[0]
                l = self._clone(src.doc_id)
                cr = fecha_baja + pd.Timedelta(days=int(self.rng.integers(1, 60)))
                fc = min(cr, pd.Timestamp(PARAMS.fecha_corte))
                l["fecha_creacion"], l["fecha_contable"] = cr, fc
                self._emit(l, "usuario_baja", f"{u} baja {fecha_baja.date()}")
                made += 1

    def monto_redondo_atipico(self):
        med = self.doc.groupby("combinacion").monto_mxn.median()
        for _ in range(self.n):
            src = self._pick(self.plantillas).iloc[0]
            l = self._clone(src.doc_id)
            base = max(5 * med[src.combinacion], 100_000.0) * self.rng.uniform(1.0, 3.0)
            r = float(np.round(base / 50_000) * 50_000)
            f = r / src.monto_mxn
            l["importe_mxn"] = (l.importe_mxn * f).round(2)
            s_tot = l.loc[l.dh == "S", "importe_mxn"].sum()
            idx = l.index[l.dh == "H"][-1]
            l.loc[idx, "importe_mxn"] -= (s_tot + l.loc[l.dh == "H", "importe_mxn"].sum())   # cuadra exacto
            self._emit(l, "monto_redondo_atipico", f"{r:,.0f}")

    def rezago_extremo(self):
        for _ in range(self.n):
            src = self._pick(self.plantillas).iloc[0]
            l = self._clone(src.doc_id)
            lag = int(self.rng.integers(45, 121))
            l["fecha_creacion"] = l.fecha_contable + pd.Timedelta(days=lag)
            self._emit(l, "rezago_extremo", f"{lag} días")

    def combinacion_nunca_vista(self):
        from .graph import doc_account_pairs
        pr = doc_account_pairs(self.ln_clean)
        seen = set(zip(pr.cuenta_a, pr.cuenta_b))
        cands = self._accounts(set(self.cuentas.grupo_analisis.dropna()))
        grp = self.cuentas.grupo_analisis
        pairs = [(a, b) for i, a in enumerate(sorted(cands)) for b in sorted(cands)[i + 1:]
                 if (a, b) not in seen and grp[a] != grp[b] and frozenset({grp[a], grp[b]}) not in _PROHIBIDOS_SIN_ORDEN]
        for _ in range(self.n):
            a, b = pairs[self.rng.integers(len(pairs))]
            if self.rng.random() < 0.5:
                a, b = b, a
            tpl = self._pick(self.plantillas).doc_id.iloc[0]
            self._emit(self._two_line(tpl, a, b), "combinacion_nunca_vista", f"{grp[a]}:{a} vs {grp[b]}:{b}")


def inject(clean: dict, master: dict, seed: int, n_per_type: int = 30, exclude_docs: set | None = None,
           tipos: list[str] | None = None) -> Inyeccion:
    """Devuelve una copia de `clean` con n_per_type documentos inyectados por tipo."""
    c = {k: v.copy() for k, v in clean.items()}
    inj = _Injector(c, master, seed, n_per_type, exclude_docs or set())
    for t in tipos or TIPOS:
        getattr(inj, t)()
    new = pd.concat(inj.new_lines, ignore_index=True)
    c["lineas"] = pd.concat([c["lineas"], new[c["lineas"].columns]], ignore_index=True)
    return Inyeccion(clean=c, etiquetas=pd.DataFrame(inj.labels), excluir=inj.excluir)
