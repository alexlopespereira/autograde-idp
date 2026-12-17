# autograde-idp

CLI cliente do **Autograder IDP-TD** — login Google via Device Code Flow, validação local e submissão de exercícios para o backend ([autograde-idp-backend](https://github.com/alexlopespereira/autograde-idp-backend)).

Plataformas suportadas: Linux, macOS, Windows. Python ≥ 3.9.

---

## Instalação (aluno)

### 1. Python 3.9+

- macOS / Linux: já vem instalado, ou `brew install python` / `apt install python3`.
- Windows: baixar de [python.org](https://www.python.org/downloads/) e marcar
  "Add Python to PATH" no instalador.

Verifique:

```bash
python --version    # Windows / venvs ativos
python3 --version   # macOS / Linux
```

### 2. Clone e instale a CLI

```bash
git clone https://github.com/alexlopespereira/autograde-idp.git
cd autograde-idp
pip install -e .
```

Isso registra o entry-point `autograde` no PATH.

O `client_id` OAuth do projeto TD-2026 já vem embutido no código — você não
precisa configurar nada para `autograde login`. O CLI fala com o `/device/code`
do Google diretamente (só client_id necessário) e delega o `/token` exchange
ao backend, que guarda o `client_secret` no Secret Manager — assim a CLI nunca
toca no secret.

Para apontar a CLI a outro projeto Google (ex.: desenvolvimento contra
staging), exporte `GOOGLE_OAUTH_CLIENT_ID` antes do `autograde login` (o
backend de staging precisa estar configurado para o mesmo client_id).

### Aula 07 · Airflow

Atualize o cliente na pasta onde clonou o projeto com `git pull --ff-only` e
`python -m pip install -e .`. Confira a versão com `autograde --version` (0.10.0 ou superior).
Baixe um [modelo Python](https://github.com/alexlopespereira/airflow-lab-idp/tree/main/exemplos)
e complete a tarefa. Na pasta onde salvou o arquivo, execute

```powershell
autograde login
autograde validar 7.1 --arquivo minha_primeira_dag.py --nome AlunoTeste
autograde status 7.1
autograde notas
```

Use um apelido que possa aparecer no log da turma. Para as demais atividades, use
`autograde validar 7.2 --arquivo bitcoin.py` ou `autograde validar 7.3 --arquivo openfda.py`.
Aguarde a abertura do laboratório e confirme a prévia. O serviço publica a DAG em um
repositório público, inicia a execução e informa os links no status. Não envie credenciais
nem dados pessoais. A nota depende da execução e da conferência do resultado.

### 3. GitHub CLI (`gh`)

A partir do **Exercício 1.2** o autograder coleta evidência local de
autenticação e operação no GitHub via `gh`. Instale antes de submeter:

- **Site oficial:** [cli.github.com](https://cli.github.com)
- **macOS (Homebrew):** `brew install gh`
- **Windows (winget):** `winget install --id GitHub.cli`
- **Windows (scoop):** `scoop install gh`
- **Debian/Ubuntu:** ver [instruções oficiais](https://github.com/cli/cli/blob/trunk/docs/install_linux.md)

Depois de instalar, autentique uma vez:

```bash
gh auth login
```

Verifique:

```bash
gh --version
gh auth status
```

> Se `gh` não estiver no PATH, o autograder marca os critérios
> `gh_authenticated`, `gh_version_capturado` e `gh_repo_view_ok` como falhos
> com mensagem `gh not found in PATH`. Isso é o comportamento esperado e não
> impede a coleta — apenas zera esses critérios na nota.

### 4. Autenticação Google (uma vez por máquina)

```bash
autograde login
```

Abre Device Code Flow no navegador. Token persistido em
`~/.git-exercicios/token.json` (chmod 0600 em Unix). Refresh é automático;
re-login obrigatório a cada ~5 meses.

Na **primeira execução** o `autograde login` prompta pelo seu **username do
GitHub** (sem `@`) e grava no perfil server-side junto com o nome do Google.
É **one-shot**: depois de gravado, o próprio aluno não pode mais editar — só
o professor corrige em caso de erro de digitação (a planilha recusa
sobrescrever célula preenchida, o que impede um aluno cravar o username de
outro). Confirme cuidadosamente quando o CLI pedir `Confirmar '<gh>'? [s/N]`.

Em shell não-interativo (CI, redirect de stdin) o prompt é pulado e o login
continua normalmente. Para conferir ou completar depois:

```bash
autograde perfil
```

---

## Consultar notas

Depois do login, use:

```powershell
autograde notas
autograde notas --quizzes
autograde notas --quizzes --disciplina td
autograde notas --quizzes --disciplina ia
```

O primeiro comando mostra as notas dos exercícios. A opção `--quizzes` mostra
as pontuações, o bônus e a última atualização para suas turmas. Use
`--disciplina td` para Transformação Digital ou `--disciplina ia` para Agentes de IA.

## Antes de tudo: `autograde doctor`

```bash
autograde doctor
```

Checa numa passada só Python, git, identidade do git, `gh`, `gh auth`, sessão
do autograde, email/turma no roster e — se você estiver dentro de um repo — se
ele é seu e se está público. Cada item que falha vem com o comando exato que
conserta. Exit code 1 se houver qualquer falha.

Travou em alguma mensagem de erro? A **[FAQ](docs/FAQ.md)** é organizada pelo
texto que aparece na tela.

---

## Uso

Dentro do diretório do repo do exercício (precisa ter `remote origin`):

```bash
autograde validar 1.2       # Transformação Digital
autograde validar ia-1.2    # Agentes de IA
```

A CLI mostra o boletim e pergunta `Deseja submeter? (s/n)`. Use
`--auto-submit` para pular o prompt em scripts.

### Id do exercício e curso

O id carrega o curso como prefixo. Sem prefixo (`1.2`) é Transformação
Digital; `ia-1.2` é Agentes de IA. Os dois cursos têm exercícios numerados
`1.x`, então o prefixo é o que mantém as notas separadas — use exatamente o id
que o enunciado do seu curso indica.

O CLI já sabe de qual repositório baixar a spec de cada curso
(`autograde_idp/curso.py`), sem configuração. Para apontar pra um fork ou
branch de teste: `AUTOGRADE_EXERCISES_BASE_URL_IA` (um curso) ou
`AUTOGRADE_EXERCISES_BASE_URL` (todos).

Outros comandos:

```bash
autograde doctor          # diagnóstico do ambiente (comece por aqui)
autograde whoami          # email, turma(s) e username do GitHub
autograde perfil          # ver/completar o cadastro no roster
autograde notas           # lista notas já submetidas
autograde login           # re-autenticar
```

### Aluno em mais de uma turma

A coluna `turma` do roster aceita várias turmas separadas por `;` — ex.:
`TD-2026-01;IA-2026-01`. Quem cursa as duas disciplinas usa **uma** linha só e
valida exercícios dos dois cursos. Cada submissão é gravada com a turma do
exercício, então os relatórios por turma continuam separados.

---

## Desenvolvimento

```bash
pip install -e ".[dev]"
pytest -q
ruff check .
```

CI roda matrix Linux/macOS/Windows automaticamente em PRs.

---

## Arquitetura

A CLI é um **cliente fino**: apenas autentica, coleta evidência local
(shell, arquivos do repo) e bate em endpoints do backend. A nota é decidida
pelo backend (juiz independente, stateless) — ver
[autograde-idp-backend](https://github.com/alexlopespereira/autograde-idp-backend).

Decisões de design completas: [autograder-design.md](https://github.com/alexlopespereira/assistente-aulas/blob/main/autograde/autograder-design.md).

## Licença

MIT.
