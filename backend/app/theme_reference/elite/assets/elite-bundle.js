/* Pack (quantity offers), added by the theme tool.
   The chosen offer is written into the product form as cart lines (items[n][id], items[n][quantity]);
   the theme's own product form then adds them all to the cart and opens the cart drawer. */
(function () {
  if (customElements.get('elite-bundle')) return;

  function formatMoney(cents, format) {
    var value = '';
    var match = (format || '{{amount}}').match(/\{\{\s*(\w+)\s*\}\}/);
    var amount = Math.round(Number(cents) || 0);
    function withDelimiters(number, precision, thousands, decimal) {
      var fixed = (number / 100).toFixed(precision);
      var parts = fixed.split('.');
      var whole = parts[0].replace(/(\d)(?=(\d{3})+(?!\d))/g, '$1' + thousands);
      return parts[1] ? whole + decimal + parts[1] : whole;
    }
    switch (match ? match[1] : 'amount') {
      case 'amount_no_decimals': value = withDelimiters(amount, 0, ',', '.'); break;
      case 'amount_with_comma_separator': value = withDelimiters(amount, 2, '.', ','); break;
      case 'amount_no_decimals_with_comma_separator': value = withDelimiters(amount, 0, '.', ','); break;
      case 'amount_with_space_separator': value = withDelimiters(amount, 2, ' ', ','); break;
      case 'amount_no_decimals_with_space_separator': value = withDelimiters(amount, 0, ' ', ','); break;
      case 'amount_with_period_and_space_separator': value = withDelimiters(amount, 2, ' ', '.'); break;
      case 'amount_with_apostrophe_separator': value = withDelimiters(amount, 2, "'", '.'); break;
      default: value = withDelimiters(amount, 2, ',', '.');
    }
    return (format || '{{amount}}').replace(/\{\{\s*\w+\s*\}\}/, value);
  }

  class EliteBundle extends HTMLElement {
    connectedCallback() {
      if (this.ready) return;
      this.ready = true;
      try {
        this.variants = JSON.parse(this.querySelector('[data-eb-variants]').textContent);
      } catch (e) {
        this.variants = [];
      }
      this.moneyFormat = this.dataset.money;
      this.options = Array.from(this.querySelectorAll('[data-option]'));
      this.form = document.getElementById(this.dataset.form);
      this.idInput = this.form ? this.form.querySelector('input[name="id"]') : null;
      this.baseId = this.idInput ? Number(this.idInput.dataset.selectedId || this.idInput.value) : null;
      if (!this.baseId && this.variants.length) this.baseId = this.variants[0].id;

      this.options.forEach((option) => {
        option.addEventListener('click', (event) => {
          if (event.target.closest('select, .eb__extra')) return;
          this.select(option);
        });
        var radio = option.querySelector('.eb__radio');
        if (radio) radio.addEventListener('change', () => this.select(option));
      });
      this.querySelectorAll('[data-variant-select], [data-gift]').forEach((input) => {
        input.addEventListener('change', () => this.update());
      });
      if (this.form) {
        this.form.addEventListener('change', (event) => {
          if (this.writing || !event.target.matches('input[name="id"]')) return;
          var id = Number(event.target.dataset.selectedId || String(event.target.value).split(',')[0]);
          if (!id) return;
          this.baseId = id;
          this.querySelectorAll('[data-variant-select]').forEach((select) => { select.value = String(id); });
          setTimeout(() => this.update(), 0);
        });
        this.form.addEventListener('submit', () => this.write(), true);
      }
      if (!this.selected()) this.select(this.options[0]);
      else this.update();
    }

    selected() {
      return this.options.find((option) => option.classList.contains('is-selected')) || null;
    }

    select(option) {
      if (!option) return;
      this.options.forEach((other) => other.classList.toggle('is-selected', other === option));
      var radio = option.querySelector('.eb__radio');
      if (radio) radio.checked = true;
      this.update();
    }

    variant(id) {
      return this.variants.find((variant) => variant.id === Number(id)) || null;
    }

    unitsOf(option) {
      var qty = Number(option.dataset.qty) || 1;
      var selects = Array.from(option.querySelectorAll('[data-variant-select]'));
      var units = [];
      for (var n = 0; n < qty; n++) {
        units.push(selects[n] ? Number(selects[n].value) : this.baseId);
      }
      return units;
    }

    totals(option) {
      var units = this.unitsOf(option);
      var price = 0;
      var compare = 0;
      units.forEach((id) => {
        var variant = this.variant(id) || this.variant(this.baseId) || { price: 0, compare: 0 };
        price += variant.price;
        compare += Math.max(variant.compare || 0, variant.price);
      });
      var qty = units.length || 1;
      var free = Math.min(Number(option.dataset.free) || 0, qty - 1);
      var discount = Number(option.dataset.discount) || 0;
      var total = Math.floor((price * (qty - free) / qty) * (100 - discount) / 100);
      return { total: total, compare: compare };
    }

    lines() {
      var option = this.selected();
      if (!option) return [];
      var counts = new Map();
      this.unitsOf(option).forEach((id) => counts.set(id, (counts.get(id) || 0) + 1));
      option.querySelectorAll('[data-gift]').forEach((gift) => {
        if (gift.checked) {
          var id = Number(gift.dataset.gift);
          counts.set(id, (counts.get(id) || 0) + 1);
        }
      });
      return Array.from(counts, (entry) => ({ id: entry[0], quantity: entry[1] }));
    }

    update() {
      this.options.forEach((option) => {
        var sums = this.totals(option);
        var price = option.querySelector('.eb__prices [data-price]');
        var compare = option.querySelector('.eb__prices [data-compare]');
        if (price) price.textContent = formatMoney(sums.total, this.moneyFormat);
        if (compare) {
          compare.textContent = formatMoney(sums.compare, this.moneyFormat);
          compare.hidden = sums.compare <= sums.total;
        }
      });
      this.write();
      this.buttonPrice();
    }

    write() {
      if (!this.form || !this.idInput) return;
      var container = this.form.querySelector('.product-form__multiple-variant-ids');
      var lines = this.lines();
      if (!container || !lines.length) return;
      this.writing = true;
      container.innerHTML = lines.map((line, index) =>
        '<input type="hidden" name="items[' + index + '][id]" value="' + line.id + '">' +
        '<input type="hidden" name="items[' + index + '][quantity]" value="' + line.quantity + '">'
      ).join('');
      // A comma tells the theme's product form to send the lines above instead of id + quantity.
      this.idInput.value = lines.map((line) => line.id).join(',') + ',';
      this.writing = false;
    }

    buttonPrice() {
      if (this.dataset.buttonPrice !== 'true' || !this.form) return;
      var button = this.form.querySelector('[type="submit"][name="add"]');
      var label = button ? button.querySelector('span') : null;
      var option = this.selected();
      if (!label || !option || button.disabled) return;
      var text = formatMoney(this.totals(option).total, this.moneyFormat);
      var base = label.dataset.ebLabel;
      if (!base || label.textContent.indexOf(' · ') === -1) {
        base = label.textContent.split(' · ')[0].trim();
        label.dataset.ebLabel = base;
      }
      var wanted = base + ' · ' + text;
      if (label.textContent !== wanted) label.textContent = wanted;
      if (!this.observer) {
        this.observer = new MutationObserver(() => {
          if (label.textContent.indexOf(' · ') === -1) setTimeout(() => this.buttonPrice(), 0);
        });
        this.observer.observe(label, { childList: true, characterData: true, subtree: true });
      }
    }
  }

  customElements.define('elite-bundle', EliteBundle);
})();
