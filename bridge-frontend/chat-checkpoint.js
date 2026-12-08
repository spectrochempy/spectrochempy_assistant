export function snapshotChatInput(model, chatModel, session, choice) {
  if (session?.processing || chatModel.writers.some(writer => writer.user.bot)) {
    throw new Error('An AI reply is still running. Wait for it to finish or stop it before restarting.');
  }
  if (model !== chatModel.input) throw new Error('Finish or cancel editing the chat message before restarting.');
  return {value:model.value, attachments:model.attachments, mentions:model.mentions, choice};
}

export class ChatCheckpointRegistry {
  constructor() {this.models = new Map();}
  register(id, model, chatModel, getSession, getChoice) {
    if (model.isDisposed || chatModel.isDisposed || this.models.has(model)) return;
    const dispose = () => {
      this.models.delete(model);
      model.onDisposed?.disconnect(dispose);
      chatModel.disposed.disconnect(dispose);
    };
    this.models.set(model, {id, snapshot:() => snapshotChatInput(model,chatModel,getSession(),getChoice())});
    model.onDisposed?.connect(dispose);
    chatModel.disposed.connect(dispose);
  }
  snapshot(pending={}) {
    return {...pending, ...Object.fromEntries([...this.models.values()].map(item => [item.id,item.snapshot()]))};
  }
}
