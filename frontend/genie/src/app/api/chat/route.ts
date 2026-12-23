import { NextRequest, NextResponse } from "next/server"

const COMMERCE_API_URL = process.env.NEXT_PUBLIC_COMMERCE_API_URL || "http://localhost:8000"

export async function POST(request: NextRequest) {
  try {
    const body = await request.json()
    const { messages, tools, user_id } = body

    // Forward to commerce API for processing
    // In a real implementation, this would call an LLM with tool calling
    // For now, we'll proxy to the commerce API or implement a simple agent here

    const token = request.headers.get("authorization")?.replace("Bearer ", "")

    if (!token) {
      return NextResponse.json({ error: "Unauthorized" }, { status: 401 })
    }

    // Create a streaming response
    const encoder = new TextEncoder()
    const stream = new ReadableStream({
      async start(controller) {
        try {
          // For demo purposes, we'll simulate a simple agent response
          // In production, this would call an LLM (OpenAI, Anthropic, etc.) with the tools

          const lastMessage = messages[messages.length - 1]
          const userQuery = lastMessage?.content || ""

          // Simple keyword-based tool calling for demo
          let toolCalls: Array<{ name: string; arguments: Record<string, unknown> }> = []

          if (userQuery.toLowerCase().includes("search") || userQuery.toLowerCase().includes("find") || userQuery.toLowerCase().includes("restaurant")) {
            toolCalls.push({
              name: "search_restaurants",
              arguments: {
                city: "Bengaluru",
                diet: "veg",
                allergens: ["peanut"],
              },
            })
          } else if (userQuery.toLowerCase().includes("menu")) {
            toolCalls.push({
              name: "get_menu",
              arguments: { restaurant_id: "R001" },
            })
          } else if (userQuery.toLowerCase().includes("add") || userQuery.toLowerCase().includes("order")) {
            toolCalls.push({
              name: "add_to_cart",
              arguments: { dish_id: "D0001", quantity: 1 },
            })
          } else if (userQuery.toLowerCase().includes("cart")) {
            toolCalls.push({
              name: "view_cart",
              arguments: {},
            })
          } else if (userQuery.toLowerCase().includes("preview")) {
            toolCalls.push({
              name: "preview_order",
              arguments: {},
            })
          } else if (userQuery.toLowerCase().includes("place") || userQuery.toLowerCase().includes("confirm")) {
            toolCalls.push({
              name: "place_order",
              arguments: { confirmation_id: "conf_demo123" },
            })
          }

          // Send tool calls if any
          if (toolCalls.length > 0) {
            const data = `data: ${JSON.stringify({ tool_calls: toolCalls })}\n\n`
            controller.enqueue(encoder.encode(data))
          }

          // Send a text response
          const responseText = toolCalls.length > 0
            ? "I'll help you with that. Let me search for options..."
            : "I'm here to help you order food! What would you like to eat today?"

          const textData = `data: ${JSON.stringify({ content: responseText })}\n\n`
          controller.enqueue(encoder.encode(textData))

          controller.enqueue(encoder.encode("data: [DONE]\n\n"))
          controller.close()
        } catch (error) {
          console.error("Stream error:", error)
          controller.error(error)
        }
      },
    })

    return new NextResponse(stream, {
      headers: {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
      },
    })
  } catch (error) {
    console.error("Chat API error:", error)
    return NextResponse.json({ error: "Internal server error" }, { status: 500 })
  }
}