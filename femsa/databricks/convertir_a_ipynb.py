"""Convierte ledgergraph_pipeline.py (formato fuente de Databricks) a ledgergraph_pipeline.ipynb.

    python databricks/convertir_a_ipynb.py

Las celdas se separan con '# COMMAND ----------'; las celdas cuyas líneas empiezan con '# MAGIC %md' son Markdown.
"""
from pathlib import Path

import nbformat

AQUI = Path(__file__).resolve().parent
src = (AQUI / "ledgergraph_pipeline.py").read_text(encoding="utf-8")
src = src.replace("# Databricks notebook source\n", "", 1)
celdas = []
for bloque in src.split("# COMMAND ----------"):
    b = bloque.strip("\n")
    if not b.strip():
        continue
    lineas = b.splitlines()
    if lineas[0].startswith("# MAGIC %md"):
        md = [l[len("# MAGIC "):] if l.startswith("# MAGIC ") else l.replace("# MAGIC", "") for l in lineas[1:]]
        celdas.append(nbformat.v4.new_markdown_cell("\n".join(md)))
    else:
        celdas.append(nbformat.v4.new_code_cell(b))
nb = nbformat.v4.new_notebook(cells=celdas, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                                                      "language_info": {"name": "python"}})
nbformat.write(nb, AQUI / "ledgergraph_pipeline.ipynb")
print(f"{len(celdas)} celdas -> {AQUI / 'ledgergraph_pipeline.ipynb'}")
