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

- Abra `livros/<livro>/texto.md` no GitHub, clique no lápis, corrija e faça o commit. O site se atualiza sozinho.
  Para editar com mais conforto, aperte `.` na página do repositório: abre um editor completo no navegador.
- Para saber por onde começar, veja `relatorio_ocr.md`: ele lista as páginas do PDF em que o OCR teve menos confiança.
- No `texto.md`, `#` marca título de tratado/livro/parte e `##` marca capítulo. Essas marcas viram o sumário do EPUB.
- Status possíveis: `automatico` (OCR com limpeza automática), `corrigido` (já passou por correção, falta revisão final) e `revisado`. Quando terminar, mude para `status: revisado` no `meta.yml`. O selo do site muda.
- Os leitores podem avisar de erros pelo link no fim de cada livro. Os avisos chegam como *Issues*.

## Refazer o OCR de um livro

Vá em **Actions → Biblioteca → Run workflow** e escreva o nome da pasta do livro. Isso **sobrescreve** o `texto.md`,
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
