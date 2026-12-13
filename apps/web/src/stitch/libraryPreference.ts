const key = 'queryproof.insights.layout';
export function defaultListView() {
  try {
    return localStorage.getItem(key) === 'list';
  } catch {
    return false;
  }
}
export function saveLibraryLayout(list: boolean) {
  localStorage.setItem(key, list ? 'list' : 'grid');
}
