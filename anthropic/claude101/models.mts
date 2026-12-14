import Anthropic from "@anthropic-ai/sdk";

const client = new Anthropic();
const models = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"];
const prompt = "Define prompt caching in two sentences.";

for (const model of models) {
  const start = Date.now();
  const response = await client.messages.create({
    model,
    max_tokens: 1024,
    messages: [{ role: "user", content: prompt }],
  });

  const { input_tokens, output_tokens } = response.usage;
  
  console.log(`\n[${model}] ${Date.now() - start}ms in=${input_tokens} out=${output_tokens}`);
  
  for (const block of response.content) {
    if (block.type === "text") console.log(block.text);
  }
}