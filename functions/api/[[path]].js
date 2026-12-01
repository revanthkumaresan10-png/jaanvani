import { handleApiRequest } from "../../edge/handlers.js";

export async function onRequest(context) {
  try {
    return await handleApiRequest(context.request, context.env);
  } catch (err) {
    return new Response(
      JSON.stringify({ detail: "Edge API Error", error: String(err?.message || err) }),
      {
        status: 500,
        headers: {
          "Content-Type": "application/json",
          "Access-Control-Allow-Origin": "*",
        },
      }
    );
  }
}
