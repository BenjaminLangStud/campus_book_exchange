document.querySelectorAll("[data-confirm-sold]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm("Mark this book as sold?")) {
      event.preventDefault();
    }
  });
});
