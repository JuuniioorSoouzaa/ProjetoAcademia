export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export async function api(path, data) {
  const response = await fetch(`/api/${path}`, data === undefined ? {} : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (response.status === 204) return undefined;
  const result = response.headers.get('Content-Type')?.includes('application/json')
    ? await response.json() : null;
  if (!response.ok || !result) {
    throw new ApiError(result?.error ?? 'Não foi possível acessar o serviço. Tente novamente.', response.status);
  }
  return result;
}
