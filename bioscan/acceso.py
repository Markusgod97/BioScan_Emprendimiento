"""
acceso.py — control de acceso por código para la versión desplegada.

Sin configuración, la plataforma queda en modo ABIERTO (demostración local o pública sin datos
reales). Con configuración hay dos roles:

    grupo   un código por grupo piloto; solo ve, procesa y borra los lotes de su grupo.
    admin   ve todos los lotes, los indicadores del piloto y la pantalla de administración.

Dónde se define (en este orden de prioridad):

    1. Secretos de Streamlit (.streamlit/secrets.toml o «Secrets» de Streamlit Community Cloud):

           [acceso]
           admin = "codigo-largo-del-administrador"
           [acceso.grupos]
           "Grupo 1" = "codigo-largo-del-grupo-1"

    2. Variables de entorno (Docker u otro servidor):

           BIOSCAN_CODIGO_ADMIN=codigo-largo-del-administrador
           BIOSCAN_CODIGOS_GRUPOS="Grupo 1=codigo-del-grupo-1;Grupo 2=codigo-del-grupo-2"

Los códigos se comparan en tiempo constante. Este módulo no depende de Streamlit.
"""
from __future__ import annotations

import hmac
import os
from dataclasses import dataclass, field
from typing import Mapping

ROL_ABIERTO = "abierto"
ROL_GRUPO = "grupo"
ROL_ADMIN = "admin"

LARGO_MINIMO_CODIGO = 10
PREFIJO_PLANTILLA = "CAMBIAR"      # los códigos de .env.example y secrets.toml.example empiezan así


@dataclass(frozen=True)
class Sesion:
    rol: str
    grupo: str | None = None

    @property
    def es_admin(self) -> bool:
        return self.rol == ROL_ADMIN

    @property
    def ve_todo(self) -> bool:
        """El modo abierto y el administrador ven todos los lotes."""
        return self.rol in (ROL_ABIERTO, ROL_ADMIN)

    def puede_ver_grupo(self, grupo: str) -> bool:
        return self.ve_todo or self.grupo == grupo


@dataclass(frozen=True)
class Config:
    admin: str | None = None
    grupos: Mapping[str, str] = field(default_factory=dict)   # nombre de grupo -> código

    @property
    def abierto(self) -> bool:
        return not self.admin and not self.grupos

    def usa_codigos_de_plantilla(self) -> bool:
        """True si algún código es el de ejemplo de la plantilla (empieza por «CAMBIAR»): es público, no protege nada."""
        codigos = ([self.admin] if self.admin else []) + list(self.grupos.values())
        return any(c.strip().upper().startswith(PREFIJO_PLANTILLA) for c in codigos)

    def advertencias(self) -> list[str]:
        """Problemas de configuración que conviene corregir antes de publicar."""
        av = []
        codigos = ([("administrador", self.admin)] if self.admin else []) + [(g, c) for g, c in self.grupos.items()]
        for nombre, codigo in codigos:
            if len(codigo) < LARGO_MINIMO_CODIGO:
                av.append(f"El código de «{nombre}» tiene menos de {LARGO_MINIMO_CODIGO} caracteres.")
        if self.usa_codigos_de_plantilla():
            av.append("Algún código es el de la plantilla (empieza por «CAMBIAR»): cámbialo por uno propio.")
        valores = [c for _, c in codigos]
        if len(set(valores)) != len(valores):
            av.append("Hay códigos repetidos: cada grupo y el administrador deben tener uno distinto.")
        return av


def _como_dict(valor) -> dict:
    return dict(valor) if valor else {}


def cargar_config(secretos: Mapping | None = None, entorno: Mapping[str, str] | None = None) -> Config:
    """Lee la configuración de acceso de los secretos y, si no hay, de las variables de entorno."""
    entorno = os.environ if entorno is None else entorno
    admin = None
    grupos: dict[str, str] = {}

    bloque = _como_dict(secretos.get("acceso")) if secretos is not None and "acceso" in secretos else {}
    if bloque:
        admin = str(bloque["admin"]).strip() if bloque.get("admin") else None
        grupos = {str(g).strip(): str(c).strip() for g, c in _como_dict(bloque.get("grupos")).items() if str(c).strip()}

    if not admin and not grupos:
        admin = (entorno.get("BIOSCAN_CODIGO_ADMIN") or "").strip() or None
        for par in (entorno.get("BIOSCAN_CODIGOS_GRUPOS") or "").split(";"):
            if "=" in par:
                g, c = par.split("=", 1)
                if g.strip() and c.strip():
                    grupos[g.strip()] = c.strip()
    return Config(admin=admin, grupos=grupos)


def _iguales(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def autenticar(config: Config, codigo: str | None) -> Sesion | None:
    """Devuelve la sesión que corresponde al código, o None si no es válido."""
    if config.abierto:
        return Sesion(ROL_ABIERTO)
    codigo = (codigo or "").strip()
    if not codigo:
        return None
    # Se recorren todos los códigos sin cortar en el primero que coincide.
    sesion = None
    if config.admin and _iguales(codigo, config.admin):
        sesion = Sesion(ROL_ADMIN)
    for grupo, cod in config.grupos.items():
        if _iguales(codigo, cod) and sesion is None:
            sesion = Sesion(ROL_GRUPO, grupo)
    return sesion
