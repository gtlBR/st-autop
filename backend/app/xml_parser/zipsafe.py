"""Leitura segura de ZIP em memória: limita nº de arquivos, tamanho e razão de compressão."""
import io
import zipfile
from dataclasses import dataclass


class ZipSecurityError(Exception):
    pass


@dataclass
class ZipLimits:
    max_files: int = 1000
    max_total_bytes: int = 200 * 1024 * 1024
    max_file_bytes: int = 2 * 1024 * 1024
    max_ratio: int = 100


def iter_zip_xml(data: bytes, limits: ZipLimits):
    """Gera (nome, bytes) dos .xml do ZIP. Nada é gravado em disco (sem path traversal)."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise ZipSecurityError("Arquivo ZIP inválido") from e
    infos = [i for i in zf.infolist() if not i.is_dir()]
    if len(infos) > limits.max_files:
        raise ZipSecurityError(f"ZIP excede o limite de {limits.max_files} arquivos")
    declared = sum(i.file_size for i in infos)
    if declared > limits.max_total_bytes:
        raise ZipSecurityError("ZIP excede o tamanho máximo descompactado")
    total = 0
    for info in infos:
        name = info.filename
        if info.flag_bits & 0x1:
            raise ZipSecurityError("ZIP criptografado não é suportado")
        if not name.lower().endswith(".xml"):
            yield name, None  # ignorado
            continue
        if info.file_size > limits.max_file_bytes:
            yield name, ValueError("XML excede o tamanho máximo permitido")
            continue
        if info.compress_size and info.file_size / max(info.compress_size, 1) > limits.max_ratio:
            raise ZipSecurityError("Razão de compressão suspeita (possível ZIP bomb)")
        # leitura limitada (não confia no tamanho declarado)
        with zf.open(info) as fh:
            content = fh.read(limits.max_file_bytes + 1)
        if len(content) > limits.max_file_bytes:
            raise ZipSecurityError("Tamanho real do XML excede o declarado (possível ZIP bomb)")
        total += len(content)
        if total > limits.max_total_bytes:
            raise ZipSecurityError("ZIP excede o tamanho máximo descompactado")
        yield name, content
