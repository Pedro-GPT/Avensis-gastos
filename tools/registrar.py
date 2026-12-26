#!/usr/bin/env python3
"""Añade un repostaje a datos.json e index.html y calcula las filas para el
registro del proyecto y el dashboard. Los cálculos salen siempre de datos.json.

  python3 tools/registrar.py --id r123 --fecha 2026-12-30 --km 336900 \
      --litros 40.10 --eurl 1.529 --importe 61.31 [--vale] [--autonomia 120] [--simular]

Si --id ya está registrado no añade nada y devuelve las mismas filas.
Con --simular no escribe ningún archivo."""
import argparse, json, re, sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TRAMO = 5000

def es(n, d):
    return f"{n:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")

def precio(n):
    return es(n, 3) if round(n, 3) == n else es(n, 4)

def parar(msg):
    sys.exit("NO REGISTRADO: " + msg)

p = argparse.ArgumentParser()
p.add_argument("--id", required=True)
p.add_argument("--fecha", required=True)
p.add_argument("--km", type=int, required=True)
p.add_argument("--litros", type=float, required=True)
p.add_argument("--eurl", type=float, required=True)
p.add_argument("--importe", type=float, required=True)
p.add_argument("--vale", action="store_true")
p.add_argument("--autonomia", type=int)
p.add_argument("--simular", action="store_true")
a = p.parse_args()

fj, fh = RAIZ / "datos.json", RAIZ / "index.html"
tj, th = fj.read_text("utf-8"), fh.read_text("utf-8")
datos = json.loads(tj)
reps = datos["repostajes"]
ya = next((r for r in reps if r.get("origen") == a.id), None)

if not ya:
    u = reps[-1]
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", a.fecha): parar("fecha no válida")
    if a.fecha < u["fecha"]: parar(f"la fecha es anterior al último repostaje ({u['fecha']})")
    if a.km <= u["km"]: parar(f"los km no superan los del último repostaje ({u['km']})")
    if min(a.litros, a.eurl, a.importe) <= 0: parar("hay un importe, litros o precio a cero")
    if a.vale and abs(a.importe - 50) > 0.001: parar("marcado como vale, pero el importe no es de 50 €")
    nv = max([r["vale"] or 0 for r in reps]) + 1 if a.vale else None
    ya = {"n": u["n"] + 1, "fecha": a.fecha, "km": a.km, "litros": a.litros, "eur_l": a.eurl,
          "importe": a.importe, "vale": nv, "origen": a.id}
    if a.autonomia is not None: ya["autonomia"] = a.autonomia
    reps.append(ya)
    extra = f', "autonomia": {a.autonomia}' if a.autonomia is not None else ""
    linea = (f'    {{"n": {ya["n"]}, "fecha": "{a.fecha}", "km": {a.km}, "litros": {a.litros:.2f}, "eur_l": {a.eurl:g}, '
             f'"importe": {a.importe:.2f}, "vale": {nv or "null"}, "origen": {json.dumps(a.id)}{extra}}}')
    tj, c1 = re.subn(r'\n  \],\n  "mantenimiento"', lambda _: ',\n' + linea + '\n  ],\n  "mantenimiento"', tj)
    tj, c2 = re.subn(r'"actualizado": "[^"]*"', f'"actualizado": "{a.fecha}"', tj)
    fila = (f"        {{n: {ya['n']}, fecha: '{a.fecha}', km_totales: {a.km}, litros: {a.litros:.2f}, eur_l: {a.eurl:g}, "
            f"importe: {a.importe:.2f}, vale: {1 if nv else 0}}}")
    th, c3 = re.subn(r"\n      \],\n      mantenimiento: \[", lambda _: ",\n" + fila + "\n      ],\n      mantenimiento: [", th)
    if (c1, c2, c3) != (1, 1, 1): parar("datos.json o index.html no tienen la forma esperada")
    if json.loads(tj)["repostajes"] != reps: parar("datos.json no ha quedado bien")
    if not a.simular:
        fj.write_text(tj, "utf-8"); fh.write_text(th, "utf-8")
    nuevo = True
else:
    nuevo = False

# Cálculos hasta este repostaje incluido
i = reps.index(ya)
hasta = reps[: i + 1]
km0 = datos["punto_cero_km"]
lit = round(sum(r["litros"] for r in hasta), 2)
imp = round(sum(r["importe"] for r in hasta), 2)
parc = ya["km"] - reps[i - 1]["km"] if i else 0
vales = [r for r in hasta if r["vale"]]
veur = round(sum(r["importe"] for r in vales), 2)
mant = round(sum(m["importe"] for m in datos["mantenimiento"]), 2)
tramos, ini, lt = [], hasta[0], 0.0
for r in hasta[1:]:
    lt = round(lt + r["litros"], 2)
    k = r["km"] - ini["km"]
    if k >= TRAMO:
        tramos.append({"n": len(tramos) + 1, "r": r, "km": k, "lit": lt, "c": round(lt / k * 100, 2)})
        ini, lt = r, 0.0
cierra = bool(tramos) and tramos[-1]["r"] is ya
rec = ya["km"] - ini["km"]
v = ya["vale"]
aut = f"Autonomía: {es(ya['autonomia'], 0)} km" if ya.get("autonomia") is not None else ""
sur = f"Surtidor: {es(ya['importe'],2)} € / {es(ya['litros'],2)} L / {precio(ya['eur_l'])} €/L"
cie = f"Cierra tramo {len(tramos)}" if cierra else ""
notas_r = ". ".join(x for x in (sur, aut, cie, "Desde la página Repostaje") if x)
notas_d = ". ".join(x for x in (f"Vale #{v}" if v else "", aut, cie) if x)
media = imp / lit
print(json.dumps({
    "nuevo": nuevo, "simulado": a.simular, "n": ya["n"], "vale_n": v,
    "registro": {
        "fila_repostajes": f"| {ya['n']} | {ya['fecha']} | {es(ya['km'],0)} | {es(parc,0)} | {es(ya['km']-km0,0)} | {es(ya['litros'],2)} | {es(lit,2)} | {precio(ya['eur_l'])} | {es(ya['importe'],2)} | {es(imp,2)} | {es(media,4)} | {'Vale nº '+str(v) if v else '—'} | {notas_r} |",
        "fila_vales": f"| {v} | {ya['fecha']} | {es(ya['km'],0)} | {es(parc,0)} | {es(ya['litros'],2)} | {precio(ya['eur_l'])} | {es(ya['importe'],2)} |" if v else None,
        "vales_usados": f"- Vales usados: {len(vales)}", "vales_total": f"- Total en vales: {es(veur,0)} €",
        "fila_tramo_cerrado": f"| {tramos[-1]['n']} | {ya['fecha']} ({es(ya['km'],0)} km) | {es(tramos[-1]['km'],0)} | {es(tramos[-1]['lit'],2)} | {es(tramos[-1]['c'],2)} |" if cierra else None,
        "tramo_en_curso": f"- Tramo {len(tramos)+1} en curso: desde {es(ini['km'],0)} km; se cierra en el primer repostaje a partir de {es(ini['km']+TRAMO,0)} km. A {es(ya['km'],0)} km: {es(rec,0)} km recorridos, {es(lt,2)} L; faltan {es(TRAMO-rec,0)} km.",
        "total_combustible": f"- Combustible: {es(imp,2)} € ({es(imp-veur,2)} € pagados + {es(veur,0)} € en vales)",
        "total_general": f"- Total general: {es(imp+mant,2)} € (de ellos, {es(veur,0)} € en vales)",
    },
    "dashboard_fila": f"        {{ num: {ya['n']}, fecha: '{ya['fecha']}', km: {ya['km']}, km_parc: {parc}, km_desde_pz: {ya['km']-km0}, lit: {ya['litros']:.2f}, lit_acum: {lit:.2f}, pl: {ya['eur_l']:g}, imp: {ya['importe']:.2f}, imp_acum: {imp:.2f}, media_pl: {media:.4f}, vale: {v or 'null'}, notas: '{notas_d}' }},",
    "resumen": f"Repostaje nº {ya['n']}" + (f" (vale nº {v})" if v else "") + f". Km totales {es(ya['km'],0)}, parciales {es(parc,0)}. Litros {es(ya['litros'],2)}, acumulados {es(lit,2)}. Precio {precio(ya['eur_l'])} €/L, media {es(media,4)} €/L. Vales: {len(vales)} ({es(veur,0)} €). " + (f"Cierra el tramo {len(tramos)}: {es(tramos[-1]['c'],2)} L/100 km." if cierra else f"Faltan {es(TRAMO-rec,0)} km para cerrar el tramo {len(tramos)+1}."),
}, ensure_ascii=False, indent=1))
