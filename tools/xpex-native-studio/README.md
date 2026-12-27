# XPeX Native Studio — GENESIS 004
Motor próprio de produção local, separado da aplicação GENESIS 003. Não é clone de HeyGen/fal. Nenhuma API paga, rede de terceiros, downloads, publicação, treinamento ou modelo neural é embutido.

## Rodar
Requisitos: Python 3.10+, Blender 4.3 (EEVEE), FFmpeg e ffprobe já instalados. A renderização usa a máquina local; energia e hardware não são gratuitos necessariamente. Este serviço não é para publicar na internet.
    
    cd tools/xpex-native-studio
    python server.py
    # abrir http://127.0.0.1:8765
    python engine.py sample.json /caminho/novo/render --audio /caminho/voz-autorizada.wav
    python -m unittest test_engine.py

O áudio é opcional e deve ser WAV PCM16 mono/estéreo 8–48 kHz (até 32 MB). O avatar robótico original tem pivôs articulados, piscar, gestos, movimento de boca dirigido pela intensidade RMS do áudio; não há sincronização fonética. Sem áudio a boca fica fechada. Prévia: até 5 s 240×426/8 fps; padrão: até 60 s 540×960/24 fps. A interface apresenta a disponibilidade real, fila de um job local, vídeo, arquivo Blender e prova SHA-256/ffprobe. A imagem de cada frame é renderizada a partir de uma cena 3D, não zoom sobre imagem parada. Renderização de 60 s e qualidade padrão ainda não homologadas. O armazenamento padrão é ~/.xpex-native-studio; definir XPEX_STUDIO_DATA para outro local. Não hospedar o serviço sem uma camada autenticada, armazenamento privado, fila persistente, limites de disco, controle de recursos, políticas de direitos e revisão independente.

## Comandos locais/MCP
O módulo mcp_local.py oferece studio_capabilities e create_avatar_video via stdio. Necessita do SDK Python MCP já instalado. Exemplo de configuração de um cliente MCP local (ajuste caminho absoluto):
    
    {"mcpServers":{"xpex-native-studio":{"command":"python","args":["/caminho/abs/tools/xpex-native-studio/mcp_local.py"]}}}

O resultado inclui ID, evidência e diretório local, não uma URL pública. O plugin privado ChatGPT ainda não está conectado a esse processo: a ponte hospedada e autenticação precisam de homologação separada. A CLI funciona mesmo sem MCP. Não passe caminhos arbitrários pelo serviço; WAV é fornecido como conteúdo autorizado. O módulo roda apenas sob o operador local.

## Próximos motores
- GPU worker local e inventário de pesos com licença e hashes. Text-to-video, image-to-video e avatar humano neural permanecem explicitamente indisponíveis até que um modelo exato, licença comercial e requisitos de memória sejam validados. Não são simulações no catálogo.
- Sincronização de fonemas PT-BR por modelo local homologado, voz local e personagens humanos articulados com ativos próprios/licenciados.
- Ponte autenticada ao plugin XPeX, rede privada e armazenamento de ativos. Sem exposição do loopback, sem custo adicional, sem merge automático e sem publicação de redes.
