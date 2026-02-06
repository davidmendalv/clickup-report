import requests
from collections import defaultdict
from datetime import datetime
import os

# ==============================
# CONFIG
# ==============================

CLICKUP_TOKEN = "pk_87349590_AEBRARQQTDSF3N7HO3E2B6HSUJDQ14X7"
LIST_ID = "901112474303"

OUTPUT_PATH = r"C:\Users\DavidMéndezAlvarado\Downloads\clickup_report\report.html"

HEADERS = {"Authorization": CLICKUP_TOKEN}

# ==============================
# UTILIDADES DE FECHA
# ==============================

def ms_to_dt(ms):
    if not ms:
        return None
    return datetime.fromtimestamp(int(ms) / 1000)

def fmt(dt):
    return dt.strftime("%Y-%m-%d") if dt else ""

def calc_days(start, end):
    if not start or not end:
        return ""
    return (end - start).days

# ==============================
# FETCH — incluye subtareas
# ==============================

def fetch_tasks():

    url = f"https://api.clickup.com/api/v2/list/{LIST_ID}/task"

    params = {
        "subtasks": "true",
        "include_closed": "true"
    }

    r = requests.get(url, headers=HEADERS, params=params)
    r.raise_for_status()

    return r.json()["tasks"]

# ==============================
# JERARQUÍA
# ==============================

def build_tree(tasks):

    children = defaultdict(list)

    for t in tasks:
        parent = t.get("parent")
        if parent:
            children[parent].append(t)

    for k in children:
        children[k].sort(key=lambda x: int(x.get("date_created", 0)))

    projects = [t for t in tasks if not t.get("parent")]

    return projects, children

# ==============================
# FLATTEN — DFS orden jerárquico
# ==============================

def flatten(project, children):

    ordered = []

    def dfs(task, level):
        ordered.append((task, level))
        for child in children.get(task["id"], []):
            dfs(child, level + 1)

    for child in children.get(project["id"], []):
        dfs(child, 1)

    return ordered

# ==============================
# CADENA FECHAS + TOTALES
# ==============================

def chain(flat):

    rows = []
    parent_map = {}

    # ---- PASO 1: calcular fechas reales
    raw = []

    for task, level in flat:

        start_dt = ms_to_dt(task.get("start_date"))
        due_dt = ms_to_dt(task.get("due_date"))

        raw.append({
            "task": task,
            "level": level,
            "start_dt": start_dt,
            "due_dt": due_dt
        })

    # ---- PASO 2: encadenar
    for i, item in enumerate(raw):

        start = item["start_dt"]

        if i + 1 < len(raw):
            end = raw[i + 1]["start_dt"] or item["due_dt"]
        else:
            end = item["due_dt"]

        days = calc_days(start, end)

        row = {
            "id": item["task"]["id"],
            "parent": item["task"].get("parent"),
            "name": item["task"]["name"],
            "level": item["level"],
            "start": fmt(start),
            "end": fmt(end),
            "days": days,
            "total": ""
        }

        rows.append(row)
        parent_map[row["id"]] = row

    # ---- PASO 3: sumar nivel 3 → nivel 2
    for r in rows:

        if r["level"] == 3 and isinstance(r["days"], int):

            pid = r["parent"]

            if pid in parent_map:

                parent = parent_map[pid]

                if parent["level"] == 2:

                    parent["total"] = (
                        parent.get("total", 0) or 0
                    ) + r["days"]

    return rows

# ==============================
# HTML — estilo oscuro original
# ==============================

def generate_html(projects, children):

    html = """
<html>
<head>
<meta charset="UTF-8">
<style>

body {
    background:#0f0f0f;
    color:white;
    font-family:Arial;
}

.card {
    border:1px solid #333;
    padding:20px;
    margin:20px;
    border-radius:8px;
    background:#1a1a1a;
}

table {
    width:100%;
    border-collapse:collapse;
}

th, td {
    border:1px solid #333;
    padding:8px;
}

th {
    background:#222;
}

.l1 {padding-left:0px}
.l2 {padding-left:30px;color:#9ecbff}
.l3 {padding-left:60px;color:#6be3ff}

</style>
</head>
<body>

<h1>Reporte ClickUp</h1>
"""

    for project in projects:

        flat = flatten(project, children)
        rows = chain(flat)

        html += f"""
<div class="card">
<h2>{project["name"]}</h2>

<table>
<tr>
<th>Tarea</th>
<th>Inicio</th>
<th>Fin encadenado</th>
<th>Días</th>
<th>Total</th>
</tr>
"""

        for r in rows:

            cls = f"l{min(r['level'],3)}"

            html += f"""
<tr>
<td class="{cls}">{r["name"]}</td>
<td>{r["start"]}</td>
<td>{r["end"]}</td>
<td>{r["days"]}</td>
<td>{r["total"] if r["level"] == 2 else ""}</td>
</tr>
"""

        html += "</table></div>"

    html += "</body></html>"

    return html

# ==============================
# MAIN
# ==============================

def main():

    print("Extrayendo tareas...")
    tasks = fetch_tasks()

    print("Construyendo jerarquía...")
    projects, children = build_tree(tasks)

    print("Generando HTML...")
    html = generate_html(projects, children)

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(html)

    print("Reporte generado:")
    print(OUTPUT_PATH)

# ==============================

if __name__ == "__main__":
    main()
