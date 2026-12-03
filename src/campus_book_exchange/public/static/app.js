document.querySelectorAll("[data-confirm-sold]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm("Mark this book as sold?")) {
      event.preventDefault();
    }
  });
});

document.querySelectorAll("[data-confirm-unlist]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm("Unlist this book? Other students will no longer see it.")) {
      event.preventDefault();
    }
  });
});

document.querySelectorAll("[data-confirm-delete]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm("Permanently delete this book and all of its offers?")) {
      event.preventDefault();
    }
  });
});

document.querySelectorAll("[data-confirm-accept]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm("Accept this offer and mark the book as sold?")) {
      event.preventDefault();
    }
  });
});

document.querySelectorAll("[data-confirm-withdraw]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm("Withdraw this offer?")) {
      event.preventDefault();
    }
  });
});
