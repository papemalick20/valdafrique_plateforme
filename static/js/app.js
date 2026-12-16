(function () {
  "use strict";
  const body = document.body;

  // --- Menu latéral (mobile) ---
  document.querySelectorAll("[data-sidebar-toggle]").forEach((bouton) =>
    bouton.addEventListener("click", () => body.classList.toggle("sidebar-open"))
  );
  document.querySelectorAll("[data-sidebar-close]").forEach((zone) =>
    zone.addEventListener("click", () => body.classList.remove("sidebar-open"))
  );
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") body.classList.remove("sidebar-open");
  });

  // --- Messages : les succès et infos disparaissent seuls après 6 secondes ---
  document.querySelectorAll(".alert[data-autohide]").forEach((alerte) => {
    setTimeout(() => bootstrap.Alert.getOrCreateInstance(alerte).close(), 6000);
  });

  // --- Confirmation par fenêtre : <button data-confirm="Message" data-confirm-titre="Titre"
  //     data-confirm-bouton="Libellé" data-confirm-style="primary|danger"> ---
  const fenetreConfirmation = document.getElementById("fenetreConfirmation");
  let boutonEnAttente = null;

  document.addEventListener("click", (e) => {
    const cible = e.target.closest("[data-confirm]");
    if (!cible) return;
    if (cible.dataset.confirme === "1") {
      delete cible.dataset.confirme;
      return;
    }
    e.preventDefault();
    e.stopPropagation();
    if (!fenetreConfirmation) {
      if (window.confirm(cible.dataset.confirm)) {
        cible.dataset.confirme = "1";
        cible.click();
      }
      return;
    }
    boutonEnAttente = cible;
    fenetreConfirmation.querySelector("[data-confirm-titre]").textContent =
      cible.dataset.confirmTitre || "Confirmer l'action";
    fenetreConfirmation.querySelector("[data-confirm-message]").textContent = cible.dataset.confirm;
    const ok = fenetreConfirmation.querySelector("[data-confirm-ok]");
    ok.textContent = cible.dataset.confirmBouton || "Confirmer";
    ok.className = "btn " + (cible.dataset.confirmStyle === "primary" ? "btn-primary" : "btn-danger");
    bootstrap.Modal.getOrCreateInstance(fenetreConfirmation).show();
  });

  if (fenetreConfirmation) {
    fenetreConfirmation.querySelector("[data-confirm-ok]").addEventListener("click", () => {
      const instance = bootstrap.Modal.getInstance(fenetreConfirmation);
      if (instance) instance.hide();
      if (boutonEnAttente) {
        boutonEnAttente.dataset.confirme = "1";
        const formulaire = boutonEnAttente.closest("form");
        if (formulaire) {
          if (typeof formulaire.requestSubmit === "function") {
            formulaire.requestSubmit(boutonEnAttente);
          } else {
            formulaire.submit();
          }
        } else {
          boutonEnAttente.click();
        }
        boutonEnAttente = null;
      }
    });
  }

  // --- Case « Afficher les mots de passe » sous les formulaires qui en contiennent ---
  document.querySelectorAll("form").forEach((form, index) => {
    const champs = form.querySelectorAll('input[type="password"]');
    if (!champs.length) return;
    const bloc = document.createElement("div");
    bloc.className = "form-check mb-3";
    bloc.innerHTML =
      '<input class="form-check-input" type="checkbox" id="voir-mdp-' + index + '">' +
      '<label class="form-check-label small" for="voir-mdp-' + index + '">Afficher les mots de passe</label>';
    bloc.querySelector("input").addEventListener("change", (e) => {
      champs.forEach((champ) => {
        champ.type = e.target.checked ? "text" : "password";
      });
    });
    const envoi = form.querySelector('button[type="submit"], input[type="submit"]');
    if (envoi) envoi.parentNode.insertBefore(bloc, envoi);
    else form.appendChild(bloc);
  });

  // --- Anti double clic : le bouton d'envoi est bloqué après la soumission ---
  document.querySelectorAll("form:not([data-no-lock])").forEach((form) => {
    if ((form.method || "get").toLowerCase() === "get") return;
    form.addEventListener("submit", () => {
      const bouton = form.querySelector('button[type="submit"]');
      if (!bouton) return;
      setTimeout(() => {
        bouton.dataset.texte = bouton.innerHTML;
        bouton.disabled = true;
        bouton.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Patientez…';
      }, 0);
    });
  });

  window.addEventListener("pageshow", (e) => {
    if (!e.persisted) return;
    document.querySelectorAll("button[data-texte]").forEach((b) => {
      b.disabled = false;
      b.innerHTML = b.dataset.texte;
    });
  });

  // --- Recherche instantanée dans un tableau ---
  document.querySelectorAll("[data-table-filter]").forEach((champ) => {
    const tableau = document.querySelector(champ.dataset.tableFilter);
    if (!tableau) return;
    champ.addEventListener("input", () => {
      const q = champ.value.trim().toLowerCase();
      tableau.querySelectorAll("tbody tr").forEach((ligne) => {
        ligne.hidden = q !== "" && !ligne.textContent.toLowerCase().includes(q);
      });
    });
  });

  // --- Choix du nombre de lignes par page ---
  document.querySelectorAll("select[data-taille]").forEach((liste) =>
    liste.addEventListener("change", () => {
      window.location.href = liste.value;
    })
  );

  // --- Info-bulles, notifications et menus déroulants de la topbar ---
  if (typeof bootstrap !== "undefined") {
    document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach((el) => new bootstrap.Tooltip(el));
    document.querySelectorAll(".toast").forEach((el) => bootstrap.Toast.getOrCreateInstance(el).show());

    if (bootstrap.Dropdown) {
      document.querySelectorAll('.topbar [data-bs-toggle="dropdown"]').forEach((btn) => {
        btn.addEventListener("click", (e) => {
          e.preventDefault();
          bootstrap.Dropdown.getOrCreateInstance(btn).toggle();
        });
      });
    }
  }
})();

document.addEventListener("click", (e) => {
  const toggleBtn = e.target.closest('.topbar [data-bs-toggle="dropdown"]');
  const allMenus = document.querySelectorAll('.topbar .dropdown-menu');

  if (!toggleBtn) {
    allMenus.forEach((m) => m.classList.remove("show"));
    document.querySelectorAll('.topbar [data-bs-toggle="dropdown"]').forEach((b) => {
      b.setAttribute("aria-expanded", "false");
    });
    return;
  }

  e.preventDefault();
  const container = toggleBtn.closest(".dropdown");
  const menu = container ? container.querySelector(".dropdown-menu") : toggleBtn.nextElementSibling;
  if (!menu) return;

  const willOpen = !menu.classList.contains("show");
  allMenus.forEach((m) => m.classList.remove("show"));
  document.querySelectorAll('.topbar [data-bs-toggle="dropdown"]').forEach((b) => {
    b.setAttribute("aria-expanded", "false");
  });

  if (willOpen) {
    menu.classList.add("show");
    toggleBtn.setAttribute("aria-expanded", "true");
  }
});