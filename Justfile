set dotenv-load := true

default:
    @just --list

docs:
  codewiki generate --github-pages

doctor *args:
    uv run -m urbackup_axi doctor {{args}}

client *args:
    uv run -m urbackup_axi client {{args}}

server *args:
    uv run -m urbackup_axi server {{args}}

test:
    uv run pytest

check:
    uv run python -m compileall src tests
