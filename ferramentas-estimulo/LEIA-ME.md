# Estímulo prático — como as páginas foram feitas

1. `linhas/`: OCR do PDF de 1762 (archive.org `estimulopraticop00bernuoft`) com Kraken + modelo CATMuS-Print
   (Zenodo 10592716), que lê o «s» longo; `margens/`: releitura das notas de margem nas imagens originais.
2. `montar.py` separa corpo, margens, cabeçalhos e palavras de chamada; `correcoes.py` tem os consertos de
   capitulares, títulos e resumos feitos à mão; `fluxo.py` junta os dois.
3. `grafia/`: modernização. `fix.py` guarda as decisões palavra por palavra; `eng.py` as regras; `lang.py` separa o
   latim; `notas_mao.py` as notas de margem corrigidas à mão; `gera.py` grava `livros/estimulo-pratico/`.

Os scripts foram rodados numa pasta de trabalho e têm caminhos fixos (`/home/claude/...`); servem de registro e de ponto de partida
para o próximo livro com «s» longo. Depois que a revisão começar, NÃO rodar `gera.py` de novo: ele apaga as correções.

Regra da grafia: muda só a ortografia («hum» → «um», «Christo» → «Cristo»), não as palavras («cousa», «dous»,
«fermoso», «pertender», «acredor» ficam). Latim e castelhano ficam como no original.
