import numpy as np
import pandas as pd
import pytest

from escaner.apuntados import COLUMNAS, CSV, CSVMal, a_statsbomb, leer, main, xg
from escaner.xg import COEF, disenar, predecir

CABECERA = ",".join(COLUMNAS)
FILA = "2026-12-05,LaLiga,Local FC,Visitante CF,directo,1,12,Local FC,Delantero Uno,{}"


def escribir(tmp_path, *resto: str):
    ruta = tmp_path / "tiros.csv"
    lineas = [CABECERA, *(FILA.format(r) for r in resto)]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return ruta


def test_el_csv_del_repo_tiene_la_cabecera_buena():
    assert CSV.read_text(encoding="utf-8").splitlines()[0] == CABECERA
    assert leer(CSV).columns.tolist() == COLUMNAS


def test_punto_de_penalti_y_porteria():
    pos = a_statsbomb(np.array([0.0, 0.0]), np.array([11.0, 5.5]))
    # 11 m son 12 yardas: el punto de penalti de StatsBomb (x = 108)
    assert pos.distance[0] == pytest.approx(12.03, abs=0.01)
    assert pos.distance[1] == pytest.approx(6.01, abs=0.01)
    # el ángulo que abren las 8 yardas de portería desde el punto de penalti
    assert pos.angle[0] == pytest.approx(2 * np.arctan(4 / 12.03), abs=1e-3)


def test_el_lado_no_cambia_nada():
    pos = a_statsbomb(np.array([-8.0, 8.0]), np.array([14.0, 14.0]))
    assert pos.distance[0] == pytest.approx(pos.distance[1])
    assert pos.angle[0] == pytest.approx(pos.angle[1])


def test_xg_igual_que_el_modelo(tmp_path):
    t = leer(escribir(tmp_path, "-3,9,PI,S,Cr,Ce,G,,"))
    b = pd.read_csv(COEF, index_col="variable").coef
    sb = a_statsbomb(np.array([-3.0]), np.array([9.0])).assign(
        body_part="Left Foot",
        first_time=True,
        shot_type="Open Play",
        play_pattern="From Corner",
        pass_category="Cross",
    )
    esperado = predecir(disenar(sb)[b.index].to_numpy(), b.to_numpy())[0]
    assert xg(t)[0] == pytest.approx(esperado)


def test_las_dudas_promedian(tmp_path):
    t = leer(escribir(tmp_path, "0,12,PD,N,J,H,Pa,,", "0,12,PD,N,J,Sin,Pa,,"))
    duda = leer(escribir(tmp_path, "0,12,PD,N,J,H/Sin,Pa,,"))
    assert xg(duda)[0] == pytest.approx(xg(t).mean())


def test_en_blanco_toma_la_referencia(tmp_path):
    blanco = leer(escribir(tmp_path, "0,20,,,,,Fu,,"))
    ref = leer(escribir(tmp_path, "0,20,PD,N,J,Sin,Fu,,"))
    assert xg(blanco)[0] == pytest.approx(xg(ref)[0])


def test_de_cabeza_nunca_es_de_primeras(tmp_path):
    t = leer(escribir(tmp_path, "0,8,Ca,S,J,Ce,G,,", "0,8,Ca,N,J,Ce,G,,"))
    si, no = xg(t)
    assert si == pytest.approx(no)


def test_la_falta_directa_no_es_lo_mismo_que_venir_de_falta(tmp_path):
    t = leer(escribir(tmp_path, "0,22,PD,N,Fd,Sin,Pa,,", "0,22,PD,N,Fa,Sin,Pa,,"))
    directa, de_falta = xg(t)
    assert directa > de_falta


@pytest.mark.parametrize(
    "resto, error",
    [
        ("0,12,PD,N,J,Xx,G,,", "pase «Xx»"),
        ("0,70,PD,N,J,H,G,,", "fondo_m fuera"),
        ("0,12,PD,N,J,H,G/Pa,,", "resultado"),
        ("abc,12,PD,N,J,H,G,,", "lateral_m no es un número"),
    ],
)
def test_errores_con_su_linea(tmp_path, resto, error):
    with pytest.raises(CSVMal, match="línea 2: " + error):
        leer(escribir(tmp_path, resto))


def test_main_resume(tmp_path, capsys):
    ruta = escribir(tmp_path, "0,12,PD,N,J,H,G,,", "5,18,PI,S/N,Co,Ot,Fu,S,")
    assert main([str(ruta)]) == 0
    salida = capsys.readouterr().out
    assert "Delantero Uno" in salida
    assert "2 tiros, 1 goles" in salida
    assert "1 con dudas" in salida and "1 apuntados tarde" in salida


def test_los_resumenes_quedan_fuera(tmp_path, capsys):
    ruta = tmp_path / "tiros.csv"
    resumen = FILA.replace(",directo,", ",resumen,")
    lineas = [
        CABECERA,
        FILA.format("0,12,PD,N,J,H,Fu,,"),
        resumen.format("0,12,PD,N,J,H,G,,"),
        FILA.format("3,9,PI,S,J,Ce,G,,"),
    ]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    assert main([str(ruta)]) == 0
    salida = capsys.readouterr().out
    assert "1 tiros de resúmenes, fuera de la cuenta" in salida
    # el xG sale de los dos en directo, aunque el índice tenga un hueco
    assert "2 tiros, 1 goles" in salida


def test_solo_resumenes(tmp_path, capsys):
    ruta = tmp_path / "tiros.csv"
    resumen = FILA.replace(",directo,", ",resumen,")
    ruta.write_text(
        CABECERA + "\n" + resumen.format("0,12,PD,N,J,H,G,,") + "\n", encoding="utf-8"
    )
    assert main([str(ruta)]) == 0
    assert "sin tiros en directo todavía" in capsys.readouterr().out


def test_comentarios_y_lineas_en_blanco_no_cuentan(tmp_path):
    ruta = tmp_path / "tiros.csv"
    lineas = [
        CABECERA,
        "# ejemplo: " + FILA.format("-6,14,PD,S,J,H/Sin,Pa,,rechace"),
        "",
        FILA.format("-3,9,PI,S,Cr,Ce,G,,"),
        FILA.format("-3,9,PI,S,Cr,Ce,X,,"),
    ]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    # la fila mala es la quinta del fichero, aunque sea la segunda que se lee
    with pytest.raises(CSVMal, match="línea 5: resultado"):
        leer(ruta)
    ruta.write_text("\n".join(lineas[:-1]) + "\n", encoding="utf-8")
    assert len(leer(ruta)) == 1


def test_tiro_a_tiro_de_un_dia(tmp_path, capsys):
    otro_dia = FILA.replace("2026-12-05", "2026-12-06")
    ruta = tmp_path / "tiros.csv"
    lineas = [
        CABECERA,
        FILA.replace(",1,12,", ",2,70,").format("0,12,PD,N,J,H,Fu,,"),
        FILA.format("3,9,PI,S,J,Ce,G,,"),
        FILA.replace(",1,12,", ",1,30,").format("0,20,PD,N,J,H/Sin,Pa,,"),
        otro_dia.format("0,6,PD,S,Co,At,G,,"),
    ]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    assert main([str(ruta), "--fecha", "2026-12-05"]) == 0
    salida = capsys.readouterr().out
    assert "Local FC - Visitante CF · 2026-12-05" in salida
    filas = [f.split() for f in salida.splitlines() if f.startswith("Delantero Uno")]
    # los tres tiros del día, en el orden del partido; el del 6 no sale
    assert [(f[2], f[3]) for f in filas] == [("1", "12"), ("1", "30"), ("2", "70")]
    assert filas[1][-1] == "dudas"
    t = leer(ruta)
    esperado = xg(t[t.fecha == "2026-12-05"]).sort_values().round(2)
    vistos = sorted(float(f[9]) for f in filas)
    assert vistos == pytest.approx(list(esperado), abs=0.005)
    assert "Delantero Uno: 3 tiros, 1 goles" in salida


def test_tiro_a_tiro_sin_tiros_ese_dia(tmp_path, capsys):
    ruta = escribir(tmp_path, "0,12,PD,N,J,H,G,,")
    assert main([str(ruta), "--fecha", "2026-12-20"]) == 0
    assert "Sin tiros en directo del 2026-12-20." in capsys.readouterr().out
