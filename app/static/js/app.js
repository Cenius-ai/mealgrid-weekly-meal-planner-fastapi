/* Mealgrid progressive enhancement — external file so the CSP can stay
   script-src 'self' with no inline script anywhere. */
(function () {
  "use strict";

  document.documentElement.classList.add("has-js");

  var emailField = document.getElementById("email");
  var passwordField = document.getElementById("password");

  /* One-click demo credential fill on the sign-in card. */
  document.querySelectorAll("[data-demo-fill]").forEach(function (button) {
    button.addEventListener("click", function () {
      if (emailField) {
        emailField.value = button.getAttribute("data-demo-email") || "";
      }
      if (passwordField) {
        passwordField.value = button.getAttribute("data-demo-password") || "";
        passwordField.focus();
      }
    });
  });

  /* Show / hide password. */
  document.querySelectorAll("[data-toggle-password]").forEach(function (button) {
    button.addEventListener("click", function () {
      var input = document.getElementById(button.getAttribute("data-toggle-password"));
      if (!input) {
        return;
      }
      var revealing = input.type === "password";
      input.type = revealing ? "text" : "password";
      button.textContent = revealing ? "Hide" : "Show";
      button.setAttribute("aria-pressed", revealing ? "true" : "false");
    });
  });

  /* Choosing a meal pre-fills the servings input with its base servings. */
  document.querySelectorAll("select[data-servings-target]").forEach(function (select) {
    select.addEventListener("change", function () {
      var target = document.getElementById(select.getAttribute("data-servings-target"));
      var option = select.options[select.selectedIndex];
      if (target && option && option.getAttribute("data-servings")) {
        target.value = option.getAttribute("data-servings");
      }
    });
  });

  /* Submit-once guard: a double click can never create two records. */
  document.querySelectorAll("form[data-submit-once]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (form.getAttribute("data-submitted") === "true") {
        event.preventDefault();
        return;
      }
      if (typeof form.checkValidity === "function" && !form.checkValidity()) {
        return;
      }
      form.setAttribute("data-submitted", "true");
      var button = form.querySelector('button[type="submit"]');
      if (button) {
        var busyLabel = button.getAttribute("data-busy-label");
        if (busyLabel) {
          button.textContent = busyLabel;
        }
        button.disabled = true;
        button.setAttribute("aria-busy", "true");
      }
    });
  });

  /* Coming back via the back/forward cache must leave forms usable again. */
  window.addEventListener("pageshow", function (event) {
    if (!event.persisted) {
      return;
    }
    document.querySelectorAll("form[data-submit-once]").forEach(function (form) {
      form.removeAttribute("data-submitted");
      form.querySelectorAll('button[type="submit"]').forEach(function (button) {
        button.disabled = false;
        button.removeAttribute("aria-busy");
      });
    });
  });
})();
