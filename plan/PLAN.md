# PLAN.md: Orchestrator Delegation Checklist

This is the master plan for the Orchestrator (Atlas) to build the Trading Harness. **Every single phase MUST go through the 5-Step Perfection Loop defined in `05_WORKFLOW_SPEC.md` (Build -> Test -> Validate -> QA -> Merge).**

## Phase 1: Foundation & State Machine (`01_STATE_MACHINE_SPEC.md`)
- [x] **1.1 Build**: Construtor implementa a classe `StateMachine` (Fases 0 a 3, cálculo de custos, normalização de ativos).
- [x] **1.2 Test**: Testador escreve testes unitários mockando diferentes Equities e ativos (Forex vs Índices).
- [x] **1.3 Validate**: Validador audita a matemática das Regras 1 e 2.
- [x] **1.4 QA**: Avaliador de Performance garante que a transição de estado custe < 1ms de processamento.

## Phase 2: The Alpha Engine & Quant Math (`04_ALPHA_ENGINE_SPEC.md`)
- [x] **2.1 Build**: Construtor implementa o UCB1 Bandit Allocator, Z-Score (StatArb), VWAP e lógica de Pyramiding.
- [x] **2.2 Test**: Testador injeta arrays de preços históricos e verifica se os sinais gerados batem com a matemática esperada.
- [x] **2.3 Validate**: Validador confirma que o Pyramiding não viola o limite de 5% de risco da Fase 3.
- [x] **2.4 QA**: Avaliador otimiza cálculos de Z-Score e VWAP (ex: usando vetorização se for Python).

## Phase 3: The Interceptor Middleware (`02_INTERCEPTOR_SPEC.md`)
- [x] **3.1 Build**: Construtor cria o `HarnessInterceptor`. Implementa checagem de Ping, Slippage, Consenso Multi-Timeframe e bloqueio de estratégias.
- [x] **3.2 Test**: Testador simula um LLM "rebelde" tentando enviar ordens direcionais na Fase 0 ou durante um Ping de 600ms. Garante que o Interceptor bloqueie tudo.
- [ ] **3.3 Validate**: Validador audita o Interceptor como um Firewall. Garante que não há rotas de bypass para o MT5.
- [ ] **3.4 QA**: Avaliador mede a latência total do Interceptor (Ping Check + MTF Check + Risk Check). Deve ser < 5ms.

## Phase 4: Emergency Daemon & Rule 3 (`03_EMERGENCY_SPEC.md`)
- [ ] **4.1 Build**: Construtor implementa o `EmergencyDaemon` (Loop de 1s, Global Flatten, Connection Drop Handler).
- [ ] **4.2 Test**: Testador mocka o `get_account_info` retornando R$ 5.000.001,00 e verifica se o `close_all_positions` é chamado instantaneamente.
- [ ] **4.3 Validate**: Validador garante que o Daemon roda em uma thread/processo isolado e não pode ser derrubado por erros no LLM.
- [ ] **4.4 QA**: Avaliador garante que o polling de 1s não sobrecarrega a CPU ou a API da corretora.

## Phase 5: Integration & End-to-End Simulation
- [ ] **5.1 Build**: Construtor une todos os módulos no `harness_main`.
- [ ] **5.2 Test**: Testador roda uma simulação E2E (End-to-End) com múltiplos agentes LLM mockados operando simultaneamente.
- [ ] **5.3 Validate**: Validador faz a revisão final da arquitetura.
- [ ] **5.4 QA**: Avaliador faz o teste de stress (Stress Test) simulando alta volatilidade (ex: PayRoll) para garantir que o Harness não engasga.