GO ?= go
NPM ?= npm
UV ?= uv
TYPST ?= typst
BENCHMARK_DIR := benchmark
FINETUNE_DIR := finetune
INFERENCE_DIR := inference
LLAMA_CONFIG := $(BENCHMARK_DIR)/config.env
MODEL_PROFILE ?= $(BENCHMARK_DIR)/model-profiles/gemma-4-e4b.env
CONTINUE_FROM ?=
comma := ,
# A continuation names its scenarios in the records; otherwise run the corpus.
ifeq ($(strip $(SCENARIO)),)
ifneq ($(strip $(CONTINUE_FROM)),)
override SCENARIO :=
else
override SCENARIO := scenarios/
endif
endif
VALIDATION ?= $(SCENARIO)
CORPUS ?= scenarios/ scenarios-held-out/
AGENT ?= all
REPEAT ?= 1
CONFIG ?=
TAG ?=
BENCHMARK_PARALLEL ?= 4
VALIDATION_PARALLEL ?= 4
RESUME ?=
RUNS ?=
BROWSER_RESULTS ?= results
BROWSER_SCENARIOS ?= scenarios
RETRIEVAL_CONFIG := $(BENCHMARK_DIR)/retrieval.env
PROBES ?= ../docs/research/kubernetes-knowledge-check/context-tasks.json
QUERIES ?= ../docs/research/retrieval-design/queries.json
CHUNKING ?= all
Q ?=
SEARCH_ARGS ?=
ANALYZE_ARGS ?=
LLAMA_DEVICE ?= vulkan

include $(LLAMA_CONFIG)
include $(RETRIEVAL_CONFIG)

ifneq ($(strip $(MODEL_PROFILE)),)
include $(MODEL_PROFILE)
COMPOSE_ENV_FILES := --env-file $(LLAMA_CONFIG) --env-file $(RETRIEVAL_CONFIG) --env-file $(MODEL_PROFILE)
else
COMPOSE_ENV_FILES := --env-file $(LLAMA_CONFIG) --env-file $(RETRIEVAL_CONFIG)
endif

# Local secrets (gitignored), e.g. OPENAI_API_KEY for hosted models.
-include $(BENCHMARK_DIR)/.env

# The llama.cpp servers (inference/) and the registry caches of the kind clusters (benchmark/).
LLAMA_COMPOSE := docker compose $(COMPOSE_ENV_FILES) -f $(INFERENCE_DIR)/docker-compose.yaml -f $(INFERENCE_DIR)/docker-compose.$(LLAMA_DEVICE).yaml
REGISTRY_COMPOSE := docker compose -f $(BENCHMARK_DIR)/docker-compose.yaml

export LLAMA_MODEL_REPOSITORY LLAMA_MODEL_REVISION LLAMA_MODEL_FILE LLAMA_MODEL_QUANTIZATION LLAMA_MODEL_SHA256 LLAMA_MODEL_NAME
export LLAMA_MODEL_DRAFT_REPOSITORY LLAMA_MODEL_DRAFT_REVISION LLAMA_MODEL_DRAFT_FILE LLAMA_MODEL_DRAFT_SHA256
export LLAMA_SPEC_TYPE LLAMA_SPEC_DRAFT_N_MAX
export LLAMA_ADAPTER_REPOSITORY LLAMA_ADAPTER_REVISION LLAMA_ADAPTER_FILE LLAMA_ADAPTER_SHA256 HF_TOKEN
export LLAMA_KV_UNIFIED_PER_SLOT LLAMA_GPU_LAYERS LLAMA_VULKAN_DEVICE LLAMA_PARALLEL
export LLAMA_FLASH_ATTN LLAMA_CACHE_TYPE_K LLAMA_CACHE_TYPE_V LLAMA_HOST LLAMA_PORT
export LLAMA_PUBLISH_HOST LLAMA_MODELS_MAX LLAMA_CLIENT_HOST
export INFERENCE_PROVIDER OPENAI_BASE_URL OPENAI_MODEL OPENAI_API_KEY OPENAI_REASONING_EFFORT OPENAI_REPLAY_REASONING
export LLAMA_REASONING LLAMA_REASONING_BUDGET LLAMA_BASE_URL LLAMA_DEVICE EMBEDDING_BASE_URL
export CORPUS_REPOSITORY CORPUS_REVISION CORPUS_SUBTREE CORPUS_DIR
export EMBEDDING_MODEL_REPOSITORY EMBEDDING_MODEL_REVISION EMBEDDING_MODEL_FILE EMBEDDING_MODEL_QUANTIZATION
export EMBEDDING_MODEL_SHA256 EMBEDDING_MODEL_NAME EMBEDDING_PORT EMBEDDING_CTX_SIZE

# FTS5 in github.com/mattn/go-sqlite3 is compiled in only with this tag.
export GOFLAGS := -tags=sqlite_fts5

# make test fails when a project's statement coverage is below this percentage.
COVERAGE_MIN := 80

BENCHMARK_CONFIG_ARGS := --config config.yaml
ifneq ($(strip $(CONFIG)),)
BENCHMARK_CONFIG_ARGS += --config $(abspath $(CONFIG))
endif
BENCHMARK_RESUME_ARGS :=
ifneq ($(strip $(RESUME)),)
BENCHMARK_RESUME_ARGS += --resume $(RESUME)
endif
BENCHMARK_CONTINUE_PATHS := $(subst $(comma), ,$(CONTINUE_FROM))
BENCHMARK_RESUME_ARGS += $(foreach path,$(BENCHMARK_CONTINUE_PATHS),--continue-from $(abspath $(path)))
BENCHMARK_SCENARIO_ARGS := $(foreach path,$(SCENARIO),--scenario $(path))
BENCHMARK_VALIDATION_ARGS := $(foreach path,$(VALIDATION),--validate $(path))
BENCHMARK_TAG_ARGS := $(foreach tag,$(TAG),--tag $(tag))
# LLAMA_BASE_URL and EMBEDDING_BASE_URL point at already running
# OpenAI-compatible llama-servers instead of starting the local ones. A profile
# with INFERENCE_PROVIDER=openai talks to a hosted API, so no server starts.
BENCHMARK_LLAMA := $(if $(or $(LLAMA_BASE_URL),$(filter openai,$(INFERENCE_PROVIDER))),,llama-start)
EMBEDDING_START := $(if $(EMBEDDING_BASE_URL),,embedding-start)
# The RAG agent embeds its search queries, so start the embedding service only
# when it is selected.
BENCHMARK_EMBEDDING := $(if $(filter all rag harness,$(subst $(comma), ,$(AGENT))),$(EMBEDDING_START))

.DEFAULT_GOAL := help

.PHONY: help test format format-check lint check download-models llama-start llama-stop llama-logs registry-start registry-stop kind-network docker-cleanup build thesis browser benchmark benchmark-validate check-corpus benchmark-go-lint finetune-test finetune-lint finetune-format finetune-format-check inference-test inference-lint inference-format inference-format-check corpus-download embedding-start embedding-stop retrieval-index retrieval-queries retrieval-evaluate retrieval-search analyze-runs benchmark-list benchmark-merge benchmark-guard

help:
	@printf '%s\n' 'Available commands:'
	@printf '  %-28s %s\n' \
		'make test' 'Run the benchmark Go tests and the finetune and inference Python tests.' \
		'make format' 'Format Go, Python, Markdown, YAML, JSON, and other supported files.' \
		'make lint' 'Run Go vet, golangci-lint, ruff and Renovate validation.' \
		'make check' 'Run test, lint, format and corpus checks.' \
		'make download-models' 'Download the configured model, drafter, LoRA adapter and embedding GGUF from Hugging Face.' \
		'make corpus-download' 'Fetch the frozen Kubernetes documentation corpus.' \
		'make embedding-start' 'Start the llama.cpp embedding server.' \
		'make embedding-stop' 'Stop the llama.cpp embedding server.' \
		'make retrieval-index' 'Build the retrieval indexes from the corpus.' \
		'make retrieval-queries' 'Generate the frozen retrieval evaluation queries.' \
		'make retrieval-evaluate' 'Evaluate the retrieval configurations on the query set.' \
		'make retrieval-search Q=TEXT' 'Search the corpus with the configured retrieval settings.' \
		'make analyze-runs' 'Score RAG searches in benchmark runs against scenario sources (ANALYZE_ARGS).' \
		'make llama-start' 'Start the llama.cpp model router.' \
		'make llama-stop' 'Stop the llama.cpp model router.' \
		'make llama-logs' 'Follow llama.cpp model router logs.' \
		'make registry-start' 'Start the pull-through image registry used by benchmark clusters.' \
		'make registry-stop' 'Stop the pull-through image registry.' \
		'make docker-cleanup' 'Remove benchmark Kind clusters, sandbox and setup containers.' \
		'make build' 'Build the benchmark, browser, retrieval and analyze executables and the kubectl guard.' \
		'make thesis' 'Compile the thesis PDF with Typst.' \
		'make browser' 'Browse benchmark run history in a terminal UI.' \
		'make benchmark' 'Run the default benchmark scenario.' \
		'make benchmark-list' 'Print the scenario files selected by SCENARIO and TAG.' \
		'make benchmark-guard' 'Build the Harness kubectl guard that make benchmark mounts into the sandbox.' \
		'make benchmark-merge' 'Merge the RUNS of one configuration, e.g. shards or repeats, into a new run.' \
		'make benchmark-validate' 'Validate benchmark scenarios with declared repairs.' \
		'make check-corpus' 'Load every scenario and its validation cases.'
	@printf '%s\n' 'Benchmark parameters:'
	@printf '  %-28s %s\n' \
		'MODEL_PROFILE=PATH' 'Overlay a model profile, e.g. benchmark/model-profiles/qwen35-4b.env.' \
		'LLAMA_BASE_URL=URL' 'Use a running llama-server instead of starting one (default: unset).' \
		'EMBEDDING_BASE_URL=URL' 'Use a running embedding server instead of starting one (default: unset).' \
		'LLAMA_DEVICE=NAME' 'llama.cpp server device: vulkan, cuda or cpu (default: vulkan).' \
		'SCENARIO=PATH...' 'Select scenario directories/files; space-separated (default: scenarios/).' \
		'VALIDATION=PATH...' 'Select validation directories/files; space-separated (default: scenarios/).' \
		'AGENT=NAME[,NAME]' 'Select all, baseline, prompt, skill, rag, or harness benchmark agents (default: all, without harness).' \
		'CONFIG=PATH' 'Overlay a benchmark YAML config file.' \
		'TAG=SELECTOR' 'Filter scenarios by tag selector, e.g. difficulty=hard (default: none).' \
		'REPEAT=N' 'Repeat each scenario or validation case (default: 1).' \
		'RUNS=RUN_ID...' 'Runs merged by benchmark-merge; space-separated.' \
		'RESUME=RUN_ID' 'Resume an incomplete benchmark run by ID.' \
		'CONTINUE_FROM=PATH...' 'Recorded attempts to continue in a fresh cluster, one per scenario (space- or comma-separated, needs AGENT=prompt).' \
		'BENCHMARK_PARALLEL=N' 'Set agentic benchmark parallelism (default: 4).' \
		'VALIDATION_PARALLEL=N' 'Set validation parallelism (default: 4).' \
		'BROWSER_RESULTS=PATH' 'Results directory for the browser (default: results).' \
		'BROWSER_SCENARIOS=PATH' 'Scenario corpus for browser task titles (default: scenarios).' \
		'CHUNKING=NAME' 'Index sections, windows or all (default: all).' \
		'PROBES=PATH' 'Knowledge-check probes for query generation (relative to benchmark/).' \
		'QUERIES=PATH' 'Query set for retrieval evaluation (relative to benchmark/).' \
		'SEARCH_ARGS=FLAGS' 'Override search settings, e.g. --mode lexical --k 3.' \
		'ANALYZE_ARGS=FLAGS' 'Run analysis flags, e.g. --condition RUN/rag --reference RUN/prompt --out DIR.'

test:
	$(MAKE) benchmark-go-test
	$(MAKE) finetune-test
	$(MAKE) inference-test

format:
	$(MAKE) benchmark-go-format
	$(MAKE) finetune-format
	$(MAKE) inference-format
	$(MAKE) prettier

format-check:
	$(MAKE) benchmark-go-format-check
	$(MAKE) finetune-format-check
	$(MAKE) inference-format-check
	$(MAKE) prettier-check

lint:
	$(MAKE) benchmark-go-vet
	$(MAKE) benchmark-go-lint
	$(MAKE) finetune-lint
	$(MAKE) inference-lint
	$(MAKE) renovate-check

check: test lint format-check check-corpus

download-models:
	cd $(INFERENCE_DIR) && $(UV) run --locked python -m inference.models --profiles $(basename $(notdir $(MODEL_PROFILE))) --embedding

llama-start: kind-network
	$(LLAMA_COMPOSE) up --detach --wait llama-server

llama-stop:
	$(LLAMA_COMPOSE) stop llama-server

llama-logs:
	$(LLAMA_COMPOSE) logs --follow llama-server

corpus-download:
	./scripts/download-corpus.sh

embedding-start:
	$(LLAMA_COMPOSE) up --detach --wait llama-embedding

embedding-stop:
	$(LLAMA_COMPOSE) stop llama-embedding

retrieval-index: $(EMBEDDING_START)
	cd $(BENCHMARK_DIR) && $(GO) run ./cmd/retrieval build-index $(BENCHMARK_CONFIG_ARGS) --chunking $(CHUNKING)

retrieval-queries: llama-start
	cd $(BENCHMARK_DIR) && $(GO) run ./cmd/retrieval generate-queries --probes $(PROBES) --out $(QUERIES)

retrieval-evaluate: $(EMBEDDING_START)
	cd $(BENCHMARK_DIR) && $(GO) run ./cmd/retrieval evaluate $(BENCHMARK_CONFIG_ARGS) --queries $(QUERIES)

retrieval-search: $(EMBEDDING_START)
	cd $(BENCHMARK_DIR) && $(GO) run ./cmd/retrieval search $(BENCHMARK_CONFIG_ARGS) $(SEARCH_ARGS) "$(Q)"

analyze-runs:
	cd $(BENCHMARK_DIR) && $(GO) run ./cmd/analyze $(ANALYZE_ARGS)

kind-network:
	@docker network create kind >/dev/null 2>&1 || true

registry-start: kind-network
	$(REGISTRY_COMPOSE) up --detach docker-registry-cache quay-registry-cache ghcr-registry-cache

registry-stop:
	$(REGISTRY_COMPOSE) stop docker-registry-cache quay-registry-cache ghcr-registry-cache

docker-cleanup:
	./scripts/docker-cleanup.sh

build: benchmark-guard
	cd $(BENCHMARK_DIR) && $(GO) build -o bin/benchmark ./cmd/benchmark
	cd $(BENCHMARK_DIR) && $(GO) build -o bin/browser ./cmd/browser
	cd $(BENCHMARK_DIR) && $(GO) build -o bin/retrieval ./cmd/retrieval
	cd $(BENCHMARK_DIR) && $(GO) build -o bin/analyze ./cmd/analyze

thesis:
	$(TYPST) compile $(if $(THESIS_FONT),--input "font=$(THESIS_FONT)") thesis/main.typ thesis/thesis.pdf

browser:
	cd $(BENCHMARK_DIR) && $(GO) run ./cmd/browser --results $(BROWSER_RESULTS) --scenarios $(BROWSER_SCENARIOS)

# The Harness's kubectl guard runs inside the sandbox image, so it is built
# without cgo for Linux.
benchmark-guard:
	cd $(BENCHMARK_DIR) && CGO_ENABLED=0 GOOS=linux $(GO) build -o bin/kubectl-guard ./cmd/kubectl-guard

benchmark: registry-start benchmark-guard $(BENCHMARK_LLAMA) $(BENCHMARK_EMBEDDING)
	cd $(BENCHMARK_DIR) && $(GO) run ./cmd/benchmark $(BENCHMARK_CONFIG_ARGS) $(BENCHMARK_SCENARIO_ARGS) $(BENCHMARK_TAG_ARGS) --agent $(AGENT) --parallel $(BENCHMARK_PARALLEL) --repeat $(REPEAT) $(BENCHMARK_RESUME_ARGS)

benchmark-list:
	@cd $(BENCHMARK_DIR) && $(GO) run ./cmd/benchmark $(BENCHMARK_CONFIG_ARGS) $(BENCHMARK_SCENARIO_ARGS) $(BENCHMARK_TAG_ARGS) $(BENCHMARK_RESUME_ARGS) --list

benchmark-merge:
	@cd $(BENCHMARK_DIR) && $(GO) run ./cmd/benchmark $(foreach run,$(RUNS),--merge $(run))

benchmark-validate: registry-start
	cd $(BENCHMARK_DIR) && $(GO) run ./cmd/benchmark $(BENCHMARK_CONFIG_ARGS) $(BENCHMARK_VALIDATION_ARGS) $(BENCHMARK_TAG_ARGS) --parallel $(VALIDATION_PARALLEL) --repeat $(REPEAT)

check-corpus:
	cd $(BENCHMARK_DIR) && for corpus in $(CORPUS); do $(GO) run ./cmd/benchmark --check-corpus $$corpus || exit 1; done

# -coverpkg counts a package as covered also by other packages' tests.
benchmark-go-test:
	cd $(BENCHMARK_DIR) && $(GO) test ./... -coverpkg=./... -coverprofile=coverage.out
	@cd $(BENCHMARK_DIR) && $(GO) tool cover -func=coverage.out | awk -v min=$(COVERAGE_MIN) \
		'/^total:/ { sub("%", "", $$3); print "benchmark coverage " $$3 "% (minimum " min "%)"; exit ($$3 < min) }'

benchmark-go-vet:
	cd $(BENCHMARK_DIR) && $(GO) vet ./...

benchmark-go-lint:
	cd $(BENCHMARK_DIR) && $(GO) tool golangci-lint run ./...

benchmark-go-format:
	cd $(BENCHMARK_DIR) && $(GO) fmt ./...

benchmark-go-format-check:
	@test -z "$$(find $(BENCHMARK_DIR) -type f -name '*.go' -print0 | xargs -0 gofmt -l)"

finetune-test:
	cd $(FINETUNE_DIR) && $(UV) run --locked --extra peft pytest -q --cov=finetune --cov-report=term:skip-covered --cov-fail-under=$(COVERAGE_MIN)

finetune-lint:
	cd $(FINETUNE_DIR) && $(UV) run --locked ruff check .

finetune-format:
	cd $(FINETUNE_DIR) && $(UV) run --locked ruff format . && $(UV) run --locked ruff check --fix .

finetune-format-check:
	cd $(FINETUNE_DIR) && $(UV) run --locked ruff format --check .

inference-test:
	cd $(INFERENCE_DIR) && $(UV) run --locked pytest -q --cov=inference --cov-report=term:skip-covered --cov-fail-under=$(COVERAGE_MIN)

inference-lint:
	cd $(INFERENCE_DIR) && $(UV) run --locked ruff check .

inference-format:
	cd $(INFERENCE_DIR) && $(UV) run --locked ruff format . && $(UV) run --locked ruff check --fix .

inference-format-check:
	cd $(INFERENCE_DIR) && $(UV) run --locked ruff format --check .

prettier:
	$(NPM) exec --no -- prettier . --write --ignore-unknown

prettier-check:
	$(NPM) exec --no -- prettier . --check --ignore-unknown

renovate-check:
	$(NPM) exec --no -- renovate-config-validator --strict renovate.json
