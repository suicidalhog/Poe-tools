# 0.64-dev — Cache e backup desktop

## Mudanças
- HTTP 304 após requisição condicional: somente o timestamp de verificação (`checked`) é persistido em `<hash>.json.gz.checked`; o gzip e a data de origem `fetched` permanecem intactos. O arquivo de metadados tem limite de 1 KiB, versão e assinatura stat (dispositivo, inode, tamanho e timestamps). Isso é uma proteção best-effort contra alterações externas, não uma autenticação criptográfica nem uma transação entre processos. Após cópia do cache para outro volume, o sidecar pode ser ignorado; a próxima consulta revalida normalmente. Versões antigas leem o gzip normalmente, com o timestamp anterior. HTTP 304 sem validador ou com falha de persistência não promove frescor. Não reduz o custo de ler/descompactar o catálogo, nem certifica a fonte.
- Manutenção do cache após gravação: remoção de payloads antigos continua limitada à meta de 96 MiB e a falhas de I/O não anulam gravação já confirmada; pequenos sidecars correspondentes são removidos e órfãos limpos. Revalidações contam para a ordem de descarte.
- Backup de perfis por blocos de 64 KiB, com limite de 64 MiB, validação anterior e assinatura conferida antes/depois. Arquivo temporário e fsync antes de troca atômica. A serialização e validação do perfil ainda exigem memória; não é uma migração para banco incremental. A escrita completa do backup continua necessária quando o perfil muda.

## Benchmark Linux offline
`cd Wraeclast_Overlay && python -B benchmark_cache_revalidation.py` — cinco repetições com 12 mil registros sintéticos. A medição da cópia de backup é isolada (12 MiB); não representa o RSS total do overlay. Bytes correspondem aos tamanhos dos arquivos lógicos escritos, sem incluir journaling, fsync, amplificação ou desgaste físico do SSD. A cópia em blocos pode demorar mais; os tempos variam com máquina e carga.

Resultados da primeira rodada: revalidação 463,218 → 112,484 ms (mediana); 3.734.548 → 113 bytes; hash do gzip inalterado no novo caminho. Backup 12.587.826 → 140.591 bytes de pico Python; 9,823 → 37,553 ms. Nenhum resultado de FPS/GPU. Veja o relatório JSON.

## Testes
`python -B -m unittest test_cache_revalidation test_stream_backup -v`. Testes unitários sem rede, com falhas simuladas, cache corrompido e troca concorrente. Para regressão completa, `python -B -m unittest discover -q`. CI Windows/Linux em Actions. Nenhuma dependência obrigatória nova. Os sete gates da 1.0 continuam abertos; Android não foi alterado.
