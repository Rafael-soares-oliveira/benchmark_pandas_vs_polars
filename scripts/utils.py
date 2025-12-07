from dataclasses import dataclass
import os
import polars as pl


def ensure_utf8_csv(filepath: str) -> str:
    """
    Converte um CSV para UTF-8 se ele não estiver nesse formato.
    Retorna o caminho do novo arquivo convertido.
    """

    base, ext = os.path.splitext(filepath)
    new_filepath = f"{base}_utf8{ext}"

    # Cache simples: Se o arquivo convertido já existe, não converte de novo.
    # Isso é CRUCIAL para o benchmark não medir o tempo de conversão repetidamente.
    if os.path.exists(new_filepath):
        return new_filepath

    chunk_size = 10 * 1024 * 1024  # 10MB por bloco

    try:
        with open(filepath, "r", encoding="iso-8859-1", errors="replace") as source:
            with open(new_filepath, "w", encoding="utf-8") as target:
                while True:
                    chunk = source.read(chunk_size)
                    if not chunk:
                        break
                    target.write(chunk)
        return new_filepath
    except Exception as e:
        if os.path.exists(new_filepath):
            os.remove(new_filepath)
        raise RuntimeError(f"Erro na conversão UTF-8: {e}")


@dataclass
class ProcessArgs:
    filepaths: dict[str, str]
    columns: dict[str, list[str]]
    dtypes: dict[str, dict[str, str]]
    replace: dict[str, dict[str, str]]


CONFIG = {
    "replace": {
        "tamestab": {
            "2": "1 a 4",
            "3": "5 a 9",
            "4": "10 a 19",
            "5": "20 a 49",
            "6": "50 a 99",
            "7": "100 a 249",
            "8": "250 a 499",
            "9": "500 a 999",
            "10": "1.000 ou mais",
        },
        "gr_instrucao": {
            "1": "Analfabeto",
            "2": "5ª Incompleto",
            "3": "5ª Completo Fundamental",
            "4": "6ª a 9ª Fundamental",
            "5": "Fundamental Completo",
            "6": "Médio Incompleto",
            "7": "Médio Completo",
            "8": "Superior Incompleto",
            "9": "Superior Completo",
            "10": "Mestrado",
            "11": "Doutorado",
            "80": "Pós-Graduação completa",
            "99": "Não Identificado",
        },
    },
    "columns": {
        "vinculos": [
            "ANO",
            "MUNICIPIO",
            "CLAS_CNAE_20",
            "GR_INSTRUCAO",
            "REM_DEZ_R$",
            "TAMESTAB",
        ],
        "cnae": ["cod_classe", "denom_classe"],
        "municipios": ["municipio", "cod_ibge"],
    },
    "filepaths": {
        "vinculos": ensure_utf8_csv("data/vinculos.csv"),
        "cnae": ensure_utf8_csv("data/cnae.csv"),
        "municipios": ensure_utf8_csv("data/municipios.csv"),
    },
    "dtypes_pandas": {
        "vinculos": {
            "ano": "int16",
            "municipio": "int32",
            "clas_cnae_20": "int32",
            "gr_instrucao": "int8",
            "rem_dez_r$": "float32",
            "tamestab": "int16",
        },
        "cnae": {"cod_classe": "str", "denom_classe": "str"},
        "municipios": {"cod_ibge": "int64", "municipio": "str"},
    },
    "dtypes_polars": {
        "vinculos": {
            "ano": pl.Int16,
            "municipio": pl.Int32,
            "clas_cnae_20": pl.Int32,
            "gr_instrucao": pl.Int8,
            "rem_dez_r$": pl.Float32,
            "tamestab": pl.Int16,
        },
        "cnae": {"cod_classe": pl.String, "denom_classe": pl.String},
        "municipios": {"cod_ibge": pl.Int32, "municipio": pl.String},
    },
}
