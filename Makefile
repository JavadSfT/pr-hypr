.DEFAULT_GOAL := help
PROFILE ?= workstation
DEBOUNCE ?= 0.4
DEV_FLAGS ?=
BACKUP ?= latest
export TARGET COMPONENT PROFILE BACKUP DEBOUNCE
CLI := ./scripts/dev/framework.sh
.PHONY: help doctor check test lint format-check targets status display dev deploy sync plan reload backups rollback logs screenshot install-plan install theme generate preview
help: ## Show commands and descriptions
	@awk 'BEGIN {FS = ":.*## "} /^[a-z-]+:.*## / {printf "%-16s %s\n", $$1, $$2}' $(MAKEFILE_LIST)
doctor: ## Diagnose host tools, permissions and selected target (read-only)
	@$(CLI) doctor
check: ## Validate local configuration, manifests and generated theme
	@$(CLI) check
test: ## Run isolated standard-library unit and integration tests
	@$(CLI) test
lint: ## Run ShellCheck (required tool)
	@$(CLI) lint
format-check: ## Check Bash formatting with optional shfmt
	@$(CLI) format-check
targets: ## List locally configured targets
	@$(CLI) targets
status: ## Inspect target deployment, versions, processes and session
	@$(CLI) status
display: ## Inspect guest resolution and available modes with interactive SSH
	@$(CLI) display --interactive
dev: ## Interactive initial sync and watcher; reads local .env by default
	@./dev.sh $(DEV_FLAGS)
deploy: ## Regenerate and deploy once with interactive SSH
	@$(CLI) sync --interactive --generate
sync: ## Validate, stage, back up, apply and reload changed components
	@$(CLI) sync
plan: ## Read-only local validation and remote deployment preview
	@$(CLI) plan
reload: ## Reload selected COMPONENT or supported components
	@$(CLI) reload
backups: ## List target recovery points
	@$(CLI) backups
rollback: ## Restore BACKUP=latest or a specific current recovery point
	@$(CLI) rollback
logs: ## Inspect recent target transaction diagnostics and config errors
	@$(CLI) logs
screenshot: ## Explicitly capture selected session to ignored output/
	@$(CLI) screenshot
install-plan: ## Show local Arch installation plan without changing files
	@$(CLI) install --dry-run
install: ## Explicit Arch installation; package upgrades need approval flag
	@$(CLI) install $(INSTALL_FLAGS)
generate: theme ## Render Lua component sources and theme templates
theme: ## Regenerate Lua component configs and semantic theme outputs
	@$(CLI) theme
preview: ## Build the offline desktop theme preview
	@$(CLI) theme preview
