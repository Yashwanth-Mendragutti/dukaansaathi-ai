export function formatRupees(paise: number): string {
  const rupees = paise / 100;
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: rupees % 1 === 0 ? 0 : 2,
  }).format(rupees);
}

export function formatStock(quantityBase: number, baseUnit: string): string {
  if (baseUnit === "gram") {
    return quantityBase >= 1000
      ? `${(quantityBase / 1000).toFixed(quantityBase % 1000 === 0 ? 0 : 2)} kg`
      : `${quantityBase} g`;
  }
  if (baseUnit === "millilitre") {
    return quantityBase >= 1000
      ? `${(quantityBase / 1000).toFixed(quantityBase % 1000 === 0 ? 0 : 2)} L`
      : `${quantityBase} ml`;
  }
  return `${quantityBase} pcs`;
}

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  });
}
