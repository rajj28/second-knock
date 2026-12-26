/** Send a request. If the connection breaks, send it again, but only where doing it twice harms nobody. */
export async function reach(send: () => Promise<Response>, repeatable: boolean, pause = 400): Promise<Response> {
  for (let left = repeatable ? 3 : 0; ; left--) {
    try {
      return await send()
    } catch (error) {
      if (!left) throw error
      await new Promise((resolve) => setTimeout(resolve, pause))
    }
  }
}

/** Reading, signing in and making a test parcel may happen twice. A customer's message or a change on the desk may not. */
export const mayRepeat = (path: string, method: string) => method === 'GET' || path === '/api/login' || path === '/api/try'
