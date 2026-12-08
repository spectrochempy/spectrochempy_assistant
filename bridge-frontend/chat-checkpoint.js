export function snapshotChatInput(model, chatModel, session, choice) {
  if (session?.processing || chatModel.writers.some(writer => writer.user.bot)) {
    throw new Error('An AI reply is still running. Wait for it to finish or stop it before restarting.');
  }
  if (model !== chatModel.input) throw new Error('Finish or cancel editing the chat message before restarting.');
  return {value:model.value, attachments:model.attachments, mentions:model.mentions, choice};
}
