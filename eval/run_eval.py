"""Corre las preguntas de evaluación y escribe eval/resultados.csv.

Uso: python eval/run_eval.py [--pausa SEGUNDOS]
"""
import argparse
import csv
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))

from backend import config  # noqa: E402
from backend.service import responder  # noqa: E402

COLUMNAS = ["id", "tipo", "pregunta", "respuesta", "fuentes", "total_cop", "correcta", "respuesta_chat_generico"]


def leer_csv(ruta: Path) -> list[dict]:
    """Lee un CSV en UTF-8, separado por comas o por punto y coma (así lo guarda Excel en español)."""
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        separador = ";" if ";" in f.readline().split("pregunta")[0] else ","
        f.seek(0)
        return list(csv.DictReader(f, delimiter=separador))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pausa", type=float, default=6, help="segundos entre preguntas (límite de la capa gratuita)")
    pausa = 0 if config.MOCK else parser.parse_args().pausa

    salida = AQUI / "resultados.csv"
    # Si ya se pegaron respuestas del chat genérico, se conservan al volver a correr.
    previas = {f["id"]: f.get("respuesta_chat_generico") or "" for f in leer_csv(salida)}
    preguntas = leer_csv(AQUI / "preguntas.csv")

    filas = []
    for i, p in enumerate(preguntas):
        if i:
            time.sleep(pausa)
        r = responder(p["pregunta"], [])
        filas.append({
            "id": p["id"],
            "tipo": p["tipo"],
            "pregunta": p["pregunta"],
            "respuesta": r["answer"] + (f" [error: {r['error']}]" if r["error"] else ""),
            "fuentes": "; ".join(s["doc"] for s in r["sources"]),
            "total_cop": r["order"]["total_cop"] if r["order"] else "",
            "correcta": "",
            "respuesta_chat_generico": previas.get(p["id"], ""),
        })
        print(f"[{i + 1}/{len(preguntas)}] {p['pregunta']}")

    with salida.open("w", encoding="utf-8-sig", newline="") as f:  # utf-8-sig: Excel muestra bien las tildes
        escritor = csv.DictWriter(f, fieldnames=COLUMNAS)
        escritor.writeheader()
        escritor.writerows(filas)

    fallidas = sum("[error:" in f["respuesta"] for f in filas)
    print(f"\nGuardado en {salida}. Preguntas con error: {fallidas}. Falta marcar a mano la columna 'correcta'.")
    if config.MOCK:
        print("Aviso: MOCK=1, las respuestas son de prueba.")


if __name__ == "__main__":
    main()
