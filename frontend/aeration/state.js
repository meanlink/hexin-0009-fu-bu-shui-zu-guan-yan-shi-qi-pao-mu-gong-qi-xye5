const prefix = "aquarium.air.";

export function select(name, value) {
  sessionStorage.setItem(prefix + name, value);
}

export function preference(name, valid, fallback) {
  const previous = sessionStorage.getItem(prefix + name);
  return valid.includes(previous) ? previous : fallback ?? valid[0];
}
