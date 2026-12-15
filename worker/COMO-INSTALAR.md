# Servidor de correções: instalação (uma vez só, ~15 minutos)

A página "Revisar" do site envia as correções para um pequeno servidor gratuito na Cloudflare.
O servidor transforma cada correção numa proposta (*pull request*) no GitHub, que você aprova ou recusa.
Enquanto o servidor não estiver configurado, o botão da página "Revisar" abre o editor do GitHub,
e aí o voluntário precisa de conta no GitHub.

Você vai precisar guardar 4 coisas ao longo do caminho: a **Site Key** e a **Secret Key** do Turnstile,
o **token do GitHub** e o **endereço do Worker**.

## 1. Conta na Cloudflare

Crie uma conta gratuita em https://dash.cloudflare.com/sign-up. Não precisa de cartão nem de domínio.

## 2. Anti-robô (Turnstile)

1. No painel da Cloudflare, abra **Turnstile** no menu da esquerda e clique em **Add widget**.
2. Nome: `biblioteca`. Em **Hostname**, adicione `sursum-catolico.github.io`.
3. Em **Widget Mode**, escolha **Managed**. Crie o widget.
4. Guarde a **Site Key** (é pública) e a **Secret Key** (é secreta).

## 3. Token do GitHub (só para este repositório)

1. No GitHub: foto do perfil → **Settings** → **Developer settings** → **Personal access tokens** →
   **Fine-grained tokens** → **Generate new token**.
2. Nome: `biblioteca-revisao`. Validade: a maior possível. Anote a data para renovar.
3. Em **Repository access**, marque **Only select repositories** e escolha `biblioteca`.
4. Em **Permissions → Repository permissions**, ponha:
   - **Contents**: Read and write
   - **Pull requests**: Read and write
5. Gere o token e copie (começa com `github_pat_`). Ele só aparece uma vez.

## 4. O Worker

1. No painel da Cloudflare: **Workers & Pages** → **Create** → **Create Worker** (modelo "Hello World").
   Nome: `biblioteca-revisao`. Clique em **Deploy**.
2. Clique em **Edit code**, apague tudo, cole o conteúdo de `worker/worker.js` deste repositório e clique em **Deploy**.
3. Volte ao Worker → **Settings** → **Variables and Secrets** → **Add**:

   | Tipo   | Nome               | Valor                              |
   |--------|--------------------|------------------------------------|
   | Secret | `GITHUB_TOKEN`     | o token do passo 3                 |
   | Secret | `TURNSTILE_SECRET` | a Secret Key do passo 2            |
   | Text   | `REPO`             | `sursum-catolico/biblioteca`        |
   | Text   | `ORIGEM`           | `https://sursum-catolico.github.io` |

4. Salve com **Deploy**.
5. Copie o endereço do Worker, que aparece no topo da página. Tem a forma `https://biblioteca-revisao.SEU-NOME.workers.dev`.

## 5. Ligar no site

No arquivo `biblioteca.yml` do repositório, preencha:

```yaml
revisao:
  worker_url: https://biblioteca-revisao.SEU-NOME.workers.dev
  turnstile_sitekey: 0x4AAAA...   # a Site Key (a pública, não a secreta)
```

Faça o commit. Quando o site for reconstruído, o botão passa a ser **Enviar correção**,
e o voluntário não precisa de cadastro.

## No dia a dia

- Cada correção aparece em **Pull requests**. Se você ativar as notificações do app do GitHub, elas chegam no celular.
- Abra a correção e veja a aba **Files changed**: em vermelho o que saiu, em verde o que entrou.
  O texto da proposta tem um link para a imagem da página.
- Para aceitar, clique em **Merge pull request**: o site, o EPUB e o PDF se atualizam sozinhos em alguns minutos.
  Para recusar, clique em **Close pull request**.
- Pode delegar: em **Settings → Collaborators**, convide revisores de confiança. Eles também poderão aprovar.
- O token do GitHub expira. Quando expirar, gere outro (passo 3) e troque o `GITHUB_TOKEN` no Worker.

O plano gratuito da Cloudflare permite 100 mil pedidos por dia, muito mais do que a revisão vai usar.

## Publicação automática

O Worker `biblioteca-revisao` está ligado a este repositório (Cloudflare → Workers Builds, pasta `/worker`).
Qualquer mudança em `worker/worker.js` ou `worker/wrangler.jsonc` que entrar no `main` é publicada sozinha.
`REPO` e `ORIGEM` estão no `wrangler.jsonc`; só as duas senhas (`GITHUB_TOKEN` e `TURNSTILE_SECRET`)
ficam no painel da Cloudflare, em **Settings → Variables and Secrets**.
