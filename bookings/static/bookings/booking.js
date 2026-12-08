(() => {
  const form = document.querySelector('[data-booking-form]');
  if (!form) return;
  const returnFares = JSON.parse(document.getElementById('return-fares').textContent);
  const percentages = {adult: 100, child: 75, senior: 65, disabled: 50};
  const output = form.querySelector('[data-fare-preview]');
  const returnSelect = form.elements.return_schedule;
  const update = () => {
    const roundTrip = form.elements.trip_type.value === 'round_trip';
    returnSelect.closest('p').hidden = !roundTrip;
    returnSelect.required = roundTrip;
    const percentage = percentages[form.elements.passenger_type.value] ?? 100;
    const price = fare => Math.floor((Math.round(Number(fare) * 100) * percentage + 50) / 100);
    let total = price(form.dataset.outboundFare);
    if (roundTrip && !returnSelect.value) {
      output.textContent = 'Choose a return to see the total';
      return;
    }
    if (roundTrip) total += price(returnFares[returnSelect.value] || 0);
    output.textContent = new Intl.NumberFormat('en-US', {style: 'currency', currency: 'USD'}).format(total / 100);
  };
  form.addEventListener('change', update);
  update();
})();
