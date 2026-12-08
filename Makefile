PYTHON := env/bin/python
PIP := env/bin/pip
LOGS := logs
FRONTEND_PORT ?= 8000

.PHONY: setup run stop clean test seed \
	run-listing run-user run-public run-frontend \
	run-listing-bg run-user-bg run-public-bg run-frontend-bg

setup:
	python3 -m venv env
	$(PIP) install -r python-libs.txt

run: stop
	@$(MAKE) --no-print-directory run-listing-bg run-user-bg run-public-bg run-frontend-bg
	@sleep 1
	@echo ""
	@echo "All services are running:"
	@echo "  Listing service   : http://localhost:6000/listings"
	@echo "  User service      : http://localhost:6001/users"
	@echo "  Public API        : http://localhost:6002/public-api/listings"
	@echo "  Web frontend      : http://localhost:$(FRONTEND_PORT)"
	@echo ""
	@echo "Logs: $(LOGS)/*.log | Stop with: make stop"

stop:
	@-for pidfile in $(LOGS)/*.pid; do \
		[ -f "$$pidfile" ] || continue; \
		pid=$$(cat "$$pidfile"); \
		if kill -0 $$pid 2>/dev/null; then \
			kill $$pid && echo "Stopped $$pidfile (pid $$pid)"; \
		fi; \
		rm -f "$$pidfile"; \
	done
	@-pkill -f "[l]isting_service.py" || true; \
	pkill -f "[u]ser_service.py" || true; \
	pkill -f "[p]ublic_api_service.py" || true; \
	pkill -f "[h]ttp.server $(FRONTEND_PORT)" || true
	@echo "Done."

clean: stop
	rm -rf $(LOGS) *.db frontend/__pycache__ __pycache__

test:
	@echo "== Health checks =="
	curl -sf http://localhost:6000/listings/ping && echo ""
	curl -sf http://localhost:6001/users/ping && echo ""
	curl -sf http://localhost:6002/public-api/ping && echo ""
	@echo "== Create user via public API =="
	curl -sf -XPOST http://localhost:6002/public-api/users \
		-H "Content-Type: application/json" \
		-d '{"name":"Test User"}' && echo ""
	@echo "== Create listing via public API =="
	curl -sf -XPOST http://localhost:6002/public-api/listings \
		-H "Content-Type: application/json" \
		-d '{"user_id":1,"listing_type":"rent","price":4500}' && echo ""
	@echo "== Get users via public API =="
	curl -sf "http://localhost:6002/public-api/users?page_num=1&page_size=5" && echo ""
	@echo "== Get listings via public API =="
	curl -sf "http://localhost:6002/public-api/listings?page_num=1&page_size=5" && echo ""
	@echo "== All tests passed =="

seed:
	@for i in 1 2 3 4 5 6 7 8 9 10; do \
		curl -sf http://localhost:6002/public-api/ping >/dev/null && break; \
		sleep 1; \
	done
	@curl -sf http://localhost:6002/public-api/ping >/dev/null || \
		(echo "Public API not reachable. Run 'make run' first." && exit 1)
	$(PYTHON) seed.py

run-listing:
	$(PYTHON) listing_service.py --port=6000 --debug=true

run-user:
	$(PYTHON) user_service.py --port=6001 --debug=true

run-public:
	$(PYTHON) public_api_service.py --port=6002 --debug=true

run-frontend:
	$(PYTHON) -m http.server $(FRONTEND_PORT) --directory frontend

run-listing-bg: | $(LOGS)
	$(PYTHON) listing_service.py --port=6000 --debug=false > $(LOGS)/listing.log 2>&1 & echo $$! > $(LOGS)/listing.pid
	@echo "Listing service started (pid $$(cat $(LOGS)/listing.pid))"

run-user-bg: | $(LOGS)
	$(PYTHON) user_service.py --port=6001 --debug=false > $(LOGS)/user.log 2>&1 & echo $$! > $(LOGS)/user.pid
	@echo "User service started (pid $$(cat $(LOGS)/user.pid))"

run-public-bg: | $(LOGS)
	$(PYTHON) public_api_service.py --port=6002 --debug=false > $(LOGS)/public.log 2>&1 & echo $$! > $(LOGS)/public.pid
	@echo "Public API service started (pid $$(cat $(LOGS)/public.pid))"

run-frontend-bg: | $(LOGS)
	$(PYTHON) -m http.server $(FRONTEND_PORT) --directory frontend > $(LOGS)/frontend.log 2>&1 & echo $$! > $(LOGS)/frontend.pid
	@echo "Frontend server started (pid $$(cat $(LOGS)/frontend.pid))"

$(LOGS):
	mkdir -p $(LOGS)
