/* Pack (quantity offers), added by the theme tool.
   The chosen offer is written into the product form as cart lines (items[n][id], items[n][quantity]);
   the theme's own product form then adds them all to the cart and opens the cart drawer.
   The prices and the texts with figures ({saved_total}...) follow the chosen variants; the countdown
   counts down to the seller's date and hides itself at the end. */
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

  function pad(number) {
    return (number < 10 ? '0' : '') + number;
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
      this.priceDisplay = this.dataset.priceDisplay || 'total';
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
      this.startTimer();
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
      var off = Number(option.dataset.off) || 0;  // amount off the total
      if (off > 0) total = Math.max(0, total - off);
      var fixed = Number(option.dataset.fixed) || 0;  // the seller's own pack price
      if (fixed > 0) total = fixed;
      return { total: total, compare: compare, qty: qty, free: free };
    }

    // The figures the texts can show, as Kaching Bundles names them
    figures(option, sums) {
      var saved = Math.max(0, sums.compare - sums.total);
      var money = (cents) => formatMoney(cents, this.moneyFormat);
      return {
        saved: saved,
        values: {
          saved_total: money(saved),
          saved_percentage: (sums.compare > 0 ? Math.floor(saved * 100 / sums.compare) : 0) + (this.dataset.pct || '%'),
          saved_amount: money(Math.floor(saved / sums.qty)),
          new_total: money(sums.total),
          new_price: money(Math.floor(sums.total / sums.qty)),
          original_total: money(sums.compare),
          original_price: money(Math.floor(sums.compare / sums.qty)),
          quantity: String(sums.qty),
          buy_quantity: String(sums.qty - sums.free),
          get_quantity: String(sums.free),
          product: this.dataset.product || ''
        }
      };
    }

    texts(option, sums) {
      var figures = this.figures(option, sums);
      option.querySelectorAll('[data-tpl]').forEach((element) => {
        var template = element.dataset.tpl || '';
        if (template.indexOf('{') === -1) return;
        var text = template.replace(/\{\s*(\w+)\s*\}/g, (all, name) =>
          Object.prototype.hasOwnProperty.call(figures.values, name) ? figures.values[name] : all);
        var empty = !text.trim() || (figures.saved <= 0 && /\{\s*saved/.test(template));
        element.textContent = text;
        if (element.classList.contains('eb__title')) return;
        element.hidden = empty;
        if (element.classList.contains('eb__ribbon')) option.classList.toggle('has-ribbon', !empty);
      });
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
        var perItem = this.priceDisplay !== 'total';
        var shown = perItem ? Math.floor(sums.total / sums.qty) : sums.total;
        var shownCompare = perItem ? Math.floor(sums.compare / sums.qty) : sums.compare;
        var price = option.querySelector('.eb__prices [data-price]');
        var compare = option.querySelector('.eb__prices [data-compare]');
        var total = option.querySelector('.eb__prices [data-total]');
        if (price) price.textContent = formatMoney(shown, this.moneyFormat);
        if (compare) {
          compare.textContent = formatMoney(shownCompare, this.moneyFormat);
          compare.hidden = shownCompare <= shown;
        }
        if (total) total.textContent = formatMoney(sums.total, this.moneyFormat);
        this.texts(option, sums);
      });
      this.write();
      this.buttonPrice();
      this.themePrice();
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

    // "The product price follows the chosen offer": the theme's price block shows the pack's price
    themePrice() {
      if (this.dataset.themePrice !== 'true' || !this.dataset.form) return;
      var holder = document.getElementById('price-' + this.dataset.form.replace(/^product-form-/, ''));
      var option = this.selected();
      if (!holder || !option) return;
      var sums = this.totals(option);
      var price = formatMoney(sums.total, this.moneyFormat);
      var compare = formatMoney(sums.compare, this.moneyFormat);
      this.settingPrice = true;
      var box = holder.querySelector('.price');
      holder.querySelectorAll('.price__regular .price-item--regular, .price-item--sale').forEach((item) => { item.textContent = price; });
      holder.querySelectorAll('.price__compare-price .price-item--regular, .price__sale s.price-item').forEach((item) => { item.textContent = compare; });
      if (box) box.classList.toggle('price--on-sale', sums.compare > sums.total);
      var badge = holder.querySelector('.price__badge-sale .nowrap');
      if (badge && sums.compare > 0) {
        var pct = Math.floor((sums.compare - sums.total) * 100 / sums.compare);
        badge.textContent = badge.textContent.replace(/\d+\s?%/, pct + '%');
      }
      this.settingPrice = false;
      if (!this.priceObserver) {
        // the theme rewrites its price when the variant changes: write the pack's price again
        this.priceObserver = new MutationObserver(() => {
          if (!this.settingPrice) setTimeout(() => this.themePrice(), 0);
        });
        this.priceObserver.observe(holder, { childList: true });
      }
    }

    startTimer() {
      var timer = this.querySelector('[data-eb-timer]');
      if (!timer) return;
      var end = Number(timer.dataset.end) * 1000;
      var left = timer.querySelector('[data-eb-left]');
      var tick = () => {
        var rest = Math.floor((end - Date.now()) / 1000);
        if (!end || rest <= 0) {
          timer.hidden = true;
          clearInterval(this.timerId);
          return;
        }
        var days = Math.floor(rest / 86400);
        var time = pad(Math.floor(rest % 86400 / 3600)) + ':' + pad(Math.floor(rest % 3600 / 60)) + ':' + pad(rest % 60);
        if (left) left.textContent = (days > 0 ? pad(days) + ':' : '') + time;
      };
      tick();
      this.timerId = setInterval(tick, 1000);
    }
  }

  customElements.define('elite-bundle', EliteBundle);
})();
