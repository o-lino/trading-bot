# 05_WORKFLOW_SPEC.md: The Perfection Loop (SDD)

Este documento define o protocolo exato de como uma funcionalidade sai do papel (Spec) e se torna código de produção no Trading Harness. O Orquestrador deve seguir este loop rigorosamente para cada item do `PLAN.md`.

## O Ciclo de Perfeição (The Perfection Loop)

Para cada módulo (ex: `StateMachine`, `Interceptor`, `AlphaEngine`), o seguinte fluxo deve ocorrer:

### Passo 1: Construção (Build)
1. O Orquestrador chama o **Construtor** e envia o arquivo de Spec correspondente.
2. O Construtor escreve o código principal (ex: `state_machine.py`).
3. O Construtor devolve o controle ao Orquestrador.

### Passo 2: Teste Adversarial (Test)
1. O Orquestrador chama o **Testador** e envia o `state_machine.py` + o Spec.
2. O Testador escreve `test_state_machine.py` usando *Mocks* rigorosos para o MetaTrader 5.
3. O Testador roda os testes.
   - **Se falhar**: O Orquestrador pega o log de erro e devolve para o Construtor (Volta ao Passo 1).
   - **Se passar**: Avança para o Passo 3.

### Passo 3: Auditoria de Conformidade (Validate)
1. O Orquestrador chama o **Validador**.
2. O Validador faz uma revisão estática do código. Ele cruza cada linha de código com as 3 Regras de Ouro.
3. Ele verifica: "É matematicamente possível o LLM burlar a Fase 0 com este código?"
   - **Se sim (Brecha encontrada)**: Rejeita com um relatório de vulnerabilidade. (Volta ao Passo 1).
   - **Se não (Seguro)**: Aprova e avança para o Passo 4.

### Passo 4: Profiling de Latência (Performance QA)
1. O Orquestrador chama o **Avaliador de Performance**.
2. O Avaliador roda ferramentas de *profiling* (ex: `cProfile` no Python) para medir o tempo de execução do módulo.
3. Ele verifica se a sobrecarga do Harness é menor que 5ms.
   - **Se for lento**: Rejeita com sugestões de otimização (ex: "Use arrays Numpy em vez de listas nativas"). (Volta ao Passo 1).
   - **Se for rápido**: Aprova.

### Passo 5: Integração (Merge)
1. Apenas após a aprovação unânime (Construtor terminou, Testador passou 100%, Validador assinou, Avaliador confirmou latência), o Orquestrador marca a tarefa como `[x] COMPLETED` no `PLAN.md`.

## Definition of Done (DoD)
Um módulo só é considerado "Pronto" se atender a todos os critérios abaixo:
- [ ] 100% de cobertura de testes (Test Coverage) nas lógicas de risco.
- [ ] 0 erros no Linter (`lsp_diagnostics` limpo).
- [ ] Aprovação explícita do Validador (Minerva).
- [ ] Tempo de execução do Interceptor < 5ms (Argus).
- [ ] Nenhuma dependência externa desnecessária que possa causar falhas de rede (exceto a API do MT5).