// Destaca automaticamente o link do menu correspondente à página atual
function marcarMenuAtivo() {
  const arquivoAtual = window.location.pathname.split("/").pop() || "index.html";
  const links = document.querySelectorAll(".navbar-apex .nav-link");

  links.forEach(link => {
    const href = (link.getAttribute("href") || "").split("/").pop() || "index.html";
    link.classList.toggle("active", href === arquivoAtual);
  });
}

document.addEventListener("DOMContentLoaded", () => {
  marcarMenuAtivo();

  // Injeta o modal de agendamento se não existir na página
  if (!document.getElementById("modalAgendamento")) {
    const modalHTML = `
      <div class="modal fade" id="modalAgendamento" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog modal-dialog-centered">
          <div class="modal-content border-0 shadow-lg rounded-4">
            <div class="modal-header bg-dark text-white rounded-top-4">
              <h5 class="modal-title fw-bold"><i class="bi bi-calendar2-week text-info me-2"></i>Agendar Atendimento</h5>
              <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
            </div>
            <div class="modal-body p-4">
              <p class="text-muted small">Selecione uma data e um horário disponível:</p>
              <div class="mb-3">
                <label class="form-label small fw-semibold">Data</label>
                <input type="date" class="form-control" id="agendaData">
              </div>
              <div class="mb-3">
                <label class="form-label small fw-semibold">Horários disponíveis</label>
                <div class="d-flex flex-wrap gap-2" id="slotsContainer">
                  <button type="button" class="slot-btn" onclick="selectSlot(this)">09:00</button>
                  <button type="button" class="slot-btn" onclick="selectSlot(this)">10:30</button>
                  <button type="button" class="slot-btn" onclick="selectSlot(this)">14:00</button>
                  <button type="button" class="slot-btn" onclick="selectSlot(this)">15:30</button>
                  <button type="button" class="slot-btn" onclick="selectSlot(this)">17:00</button>
                </div>
              </div>
              <div class="mb-2">
                <label class="form-label small fw-semibold">Seu nome / empresa</label>
                <input type="text" class="form-control" placeholder="Ex.: João Silva — Empresa X">
              </div>
            </div>
            <div class="modal-footer border-0">
              <button class="btn btn-light" data-bs-dismiss="modal">Cancelar</button>
              <button class="btn btn-cyan" onclick="confirmarAgendamento()">Confirmar agendamento</button>
            </div>
          </div>
        </div>
      </div>`;
    document.body.insertAdjacentHTML("beforeend", modalHTML);
  }

  // Data mínima = hoje
  const dataInput = document.getElementById("agendaData");
  if (dataInput) {
    const today = new Date().toISOString().split("T")[0];
    dataInput.min = today;
    dataInput.value = today;
  }

  // Fecha o menu mobile ao clicar em links que trocam de página
  const navMenu = document.getElementById("navMenu");
  if (navMenu) {
    navMenu.querySelectorAll("a.nav-link, a.btn").forEach(link => {
      link.addEventListener("click", () => {
        const href = link.getAttribute("href") || "";
        if (href && !href.startsWith("#") && href !== "#") {
          navMenu.classList.remove("show", "collapsing");
          navMenu.style.height = "";
          navMenu.classList.add("collapse");
        }
      });
    });

    navMenu.querySelectorAll("[data-bs-toggle='modal']").forEach(btn => {
      btn.addEventListener("click", () => {
        const inst = bootstrap.Collapse.getInstance(navMenu);
        if (inst) inst.hide();
      });
    });
  }
});

// Limpa estados travados ao voltar pelo histórico
window.addEventListener("pageshow", () => {
  marcarMenuAtivo();

  const navMenu = document.getElementById("navMenu");
  if (navMenu) {
    navMenu.classList.remove("collapsing");
    navMenu.style.height = "";
    if (!navMenu.classList.contains("show")) {
      navMenu.classList.add("collapse");
    }
  }
});

function selectSlot(btn) {
  document.querySelectorAll(".slot-btn").forEach(b => b.classList.remove("selected"));
  btn.classList.add("selected");
}

function confirmarAgendamento() {
  const data = document.getElementById("agendaData").value;
  const slot = document.querySelector(".slot-btn.selected");
  if (!data || !slot) {
    alert("Por favor, escolha uma data e um horário.");
    return;
  }
  alert(`Agendamento solicitado para ${data} às ${slot.textContent}!`);
  bootstrap.Modal.getInstance(document.getElementById("modalAgendamento"))?.hide();
}