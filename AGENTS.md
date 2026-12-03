# Guia para trabalhar no CV

- Confira o estado do Git e a issue antes de editar. Preserve alterações, mídias e resultados locais. Use a [main consolidada](docs/DECISOES.md) como base e abra branches curtas para mudanças revisáveis.
- Comece pelo [guia de instalação](docs/INSTALACAO_E_USO.md) e pelo [guia do projeto](docs/GUIA_PROJETO.md). Consulte o [relatório](docs/RELATORIO_CV.md) antes de escolher detector, configuração ou protocolo de avaliação.
- Reutilize o pipeline e seus módulos de captura, detecção, rastreamento e eventos. Mantenha regras de domínio fora do CLI. Use configurações versionadas para variar os experimentos.
- Preserve as passagens v1 do CLI e revise mudanças no [contrato v2](docs/CONTRATO_EVENTOS_V2.md) com o ERP. Um `track_id` identifica uma trilha dentro de uma fonte e sessão.
- Para mudanças de código, cubra regressões relevantes e execute os checks do README. Na PR, indique o escopo, as evidências e os critérios ainda pendentes. Encerre issues quando seus critérios forem cumpridos.
- Registre commit, origem e SHA-256 da mídia e dos pesos, parâmetros, hardware e métricas no protocolo de cada ensaio. Separe dados de ajuste dos dados de avaliação. Mantenha mídias, pesos, eventos locais e credenciais fora do Git.
