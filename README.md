# Biblioteca de Clássicos Católicos

Livros em domínio público, transcritos automaticamente dos escaneamentos e publicados como site,
EPUB e PDF. Tudo roda no GitHub Actions, de graça.

## Como adicionar um livro

1. Crie uma pasta em `livros/` com um nome curto, sem acentos nem espaços (ex.: `liberalismo-es-pecado`).
2. Copie `livros/ejercicio-perfeccion-2/meta.yml` para essa pasta e preencha.
3. Ponha o escaneamento como `fonte.pdf` na mesma pasta.
   Se o PDF passar de 100 MB (limite do GitHub), deixe-o de fora e coloque o link de download em `fonte_url` no `meta.yml`
   (por exemplo, o link "PDF" de um item do archive.org).
4. Faça o commit. Pelo site do GitHub: **Add file → Upload files**, arraste a pasta e clique em **Commit changes**.

Depois, o GitHub sozinho:

- faz o OCR (Tesseract) e a limpeza: cabeçalhos, números de página, hifenização e títulos de capítulo;
- grava no repositório `texto.md` (o texto editável), `ocr_bruto.txt` e `relatorio_ocr.md` (as páginas mais duvidosas);
- gera o EPUB, o PDF (A5) e a página do livro, e atualiza o site.

Para acompanhar, use a aba **Actions**. Um livro de 600 páginas leva uns 15 a 30 minutos.

## Como revisar

### Pelo site (qualquer pessoa, sem cadastro)

Cada livro tem o botão **Ajudar a revisar**. Ele mostra a imagem escaneada de cada página
ao lado do texto. Quem revisa corrige e clica em **Enviar correção**.
A correção chega como *pull request*, e você aprova com **Merge** (veja `worker/COMO-INSTALAR.md`).

### Direto no repositório

- O texto de cada livro fica em `livros/<livro>/paginas/0001.txt`, `0002.txt`… (uma página por arquivo,
  na mesma numeração da página "Revisar"). O livro final é montado a partir delas.
- Títulos: uma linha começando com `# ` (livro, parte) ou `## ` (capítulo) vira título e entra no sumário.
  Linhas que começam com `CAPÍTULO`, `TRATADO`, `LIBRO` etc. já são reconhecidas sozinhas.
- Páginas que não devem entrar no livro (folha de rosto, índices, marcas d'água) vão em
  `paginas_ignorar` no `meta.yml`, por exemplo `paginas_ignorar: 1-7, 59, 234-238`.
- `relatorio_ocr.md` lista as páginas em que o OCR teve menos confiança.
- Status do livro no `meta.yml`: `automatico` (só OCR), `corrigido` (já corrigido, falta a revisão final)
  ou `revisado`.
- Livros importados de um EPUB já pronto (sem escaneamento): ponha o `texto.md` na pasta e rode `python scripts/trechos.py SLUG`,
  que o divide em trechos (`paginas/`) para a revisão. A partir daí, corrija em `paginas/`; `origem.md` é só o texto automático.

## Año Cristiano

Os 12 volumes (`livros/ano-cristiano-*`) são montados por `scripts/importar_ano_cristiano.py` com os textos do
repositório [ano-cristiano](https://github.com/sursum-catolico/ano-cristiano), a cada publicação do site: o texto
corrigido (`fiel/`) quando existe, senão o OCR. As páginas daqui (`paginas/`) são atualizadas a cada
publicação, sem perder as correções feitas na página **Revisar** (ver `scripts/trechos.py`). Essas correções não vão sozinhas para o podcast.
Os títulos dos dias ficam em `scripts/ano-cristiano-titulos.yml`.

## Refazer o OCR de um livro

Vá em **Actions → Biblioteca → Run workflow** e escreva o nome da pasta do livro. Isso **apaga as páginas revisadas** e refaz tudo do zero,
então só faça antes de começar a revisão.

## Configuração única (primeira vez)

**Settings → Pages → Build and deployment → Source: GitHub Actions.**
O site fica em `https://<usuario>.github.io/<repositorio>/`.

## Domínio público — confira antes de publicar

- No Brasil e na Argentina, a obra entra em domínio público 70 anos após a morte do autor. Isso vale **também para o tradutor**.
- Edições modernas com notas, introdução ou atualização de texto podem ter direitos próprios. Prefira escaneamentos de edições antigas
  e registre em `edicao_origem` qual edição foi usada.

## Rodar no próprio computador (opcional)

Precisa de Python 3, Tesseract (com os idiomas), Poppler e Pandoc.

```
pip install pyyaml weasyprint
python scripts/ocr.py
python scripts/construir.py   # o site fica em dist/
```

## Idiomas do site

Os livros ficam sempre no idioma original. A interface (menus, botões, "Como colaborar") sai em
cada idioma listado em `idiomas:` no `biblioteca.yml`: o primeiro na raiz do site, os outros em
`/pt/`, `/en/`... Os textos estão em `textos-site.yml`. A página de cada livro usa o idioma do próprio livro.
Para publicar em inglês, acrescente `en` à lista (os textos já estão prontos).
