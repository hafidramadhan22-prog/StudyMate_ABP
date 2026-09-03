const TITLE_WORDS = /^(dr|dra|drh|drs|ir|prof|h|hj|km)\.?$/i;

export function nameInitials(name: string): string {
  const baseName = name.split(",")[0];
  const words = baseName.trim().split(/\s+/).filter((word) => {
    if (!word) return false;
    if (TITLE_WORDS.test(word)) return false;
    return true;
  });

  if (words.length === 0) return (name.trim()[0] ?? "?").toUpperCase();
  const first = words[0][0];
  const last = words[words.length - 1][0];
  return `${first}${words.length === 1 ? "" : last}`.toUpperCase();
}