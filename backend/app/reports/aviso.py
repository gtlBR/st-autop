"""Aviso de pendências para exportações (Excel e PDF)."""


def aviso_pendencias(tot) -> str | None:
    """Texto do aviso exibido no topo do Excel e do PDF quando há itens pendentes. None se não houver."""
    if not tot.get("pendentes"):
        return None
    partes = []
    for chave, txt in (("pendentes_sem_cadastro", "sem cadastro do NCM (nenhum valor calculado)"),
                       ("pendentes_sem_parametro", "sem parâmetro de MVA/alíquota vigente (nenhum valor calculado)"),
                       ("pendentes_validacao", "calculados só como prévia, pendentes de validação do cadastro"),
                       ("nao_apurados", "ainda não apurados")):
        if tot.get(chave):
            partes.append(f"{tot[chave]} {txt}")
    return (f"ATENÇÃO: TOTAL PRELIMINAR. {tot['pendentes']} de {tot.get('itens', 0)} itens estão pendentes: "
            + "; ".join(partes) + ". O total definitivo não inclui esses itens e pode mudar depois do cadastro e da validação.")
