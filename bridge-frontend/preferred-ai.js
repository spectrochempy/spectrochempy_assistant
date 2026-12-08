import React, {useEffect, useState} from 'react';
import {ServerConnection} from '@jupyterlab/services';
import {registerCheckpoint, restoreInput} from './restart-state';

// Keep the native chat, send/stop controls, model protocol and persona-specific
// controls. Replace only the picker that otherwise forgets its initial choice.
export const preferredAIPlugin = {
  id: 'scpy-assistant:preferred-ai',
  autoStart: true,
  activate: async app => {
    // Load the provider's tokens from its shared package; do not bundle a second
    // token identity, and keep the base Assistant usable without optional AI.
    let chatAPI, personaAPI;
    try {
      [chatAPI, personaAPI] = await Promise.all([import('@jupyter/chat'), import('@jupyter-ai/persona-manager')]);
    } catch (_) {return;}
    const [factory, sessions, controls] = await Promise.all([
      app.resolveOptionalService(chatAPI.IInputToolbarRegistryFactory),
      app.resolveOptionalService(personaAPI.IPersonaSessionRegistry),
      app.resolveOptionalService(personaAPI.IPersonaControlRegistry)
    ]);
    if (!factory || !sessions) return;
    const {PERSONA_SELECTED_EVENT_SCHEMA_ID} = personaAPI;
    const settings = app.serviceManager.serverSettings;
    const endpoint = settings.baseUrl.replace(/\/$/, '') + '/scpy-assistant/ai-preference';
    const choices = new WeakMap();
    let writes = Promise.resolve();
    const request = async value => {
      const response = await ServerConnection.makeRequest(endpoint, value === undefined ? {method:'GET'} :
        {method:'POST', body:JSON.stringify(value), headers:{'Content-Type':'application/json'}}, settings);
      const data = await response.json();
      if (!response.ok) throw new Error(data.message || 'Could not remember the AI connector.');
      return data;
    };
    const read = async () => {await writes.catch(() => {}); return request();};
    const remember = value => {
      writes = writes.catch(() => {}).then(() => request(value));
      return writes;
    };
    const h = React.createElement;
    function PreferredPicker({model, chatModel}) {
      const [choice, setChoice] = useState(() => choices.get(model) || null);
      const [chatId, setChatId] = useState(chatModel?.id || null);
      const [error, setError] = useState('');
      const [, refresh] = useState(0);
      useEffect(() => {
        let alive = true;
        chatModel?.ready.then(async id => {
          if (!alive) return;
          setChatId(id || chatModel.id);
          if (model === chatModel.input) {
            try {
              await restoreInput(settings, id || chatModel.id, saved => {
                if (!alive || model.isDisposed) return false;
                model.value = saved.value;
                for (const attachment of saved.attachments || []) model.addAttachment?.(attachment);
                for (const mention of saved.mentions || []) model.addMention?.(mention);
                if (saved.choice) {choices.set(model,saved.choice); setChoice(saved.choice);}
              });
            } catch (exc) {setError('Could not restore the unsent draft: ' + exc.message);}
          }
        });
        if (!choices.has(model)) {
          model.updateMetadata({to_persona:null});
          read().then(value => {
            if (alive && !choices.has(model)) setChoice({selectedId:value.persona_id, name:value.name, preferences:{}});
          }).catch(exc => {if (alive) {setError(exc.message); setChoice({selectedId:null, preferences:{}});}});
        }
        return () => {alive = false;};
      }, [model, chatModel]);
      useEffect(() => {
        if (!chatId || !chatModel) return;
        return registerCheckpoint(() => {
          if (chatModel.writers.some(writer => writer.user.bot)) throw new Error('An AI reply is still running. Wait for it to finish or stop it before restarting.');
          if (model !== chatModel.input) throw new Error('Finish or cancel editing the chat message before restarting.');
          return [chatId, {value:model.value, attachments:model.attachments, mentions:model.mentions, choice:choices.get(model)}];
        });
      }, [model, chatModel, chatId]);
      const session = chatId ? sessions.get(chatId) : null;
      useEffect(() => {
        if (!session) return;
        const changed = () => refresh(value => value + 1);
        session.changed.connect(changed);
        return () => session.changed.disconnect(changed);
      }, [session]);
      useEffect(() => {
        if (!chatModel || !chatId) return;
        const discard = () => sessions.discard(chatId);
        chatModel.disposed.connect(discard);
        return () => chatModel.disposed.disconnect(discard);
      }, [chatModel, chatId]);
      const personas = session?.personas || [];
      const selectedId = choice?.selectedId || null;
      const available = !!selectedId && personas.some(persona => persona.id === selectedId);
      const state = available ? session.getPersona(selectedId) : null;
      const preferences = choice?.preferences?.[selectedId] || {modelId:null, modelSettings:{}, settings:{}};
      useEffect(() => {
        if (!choice) return;
        choices.set(model, choice);
        model.updateMetadata({to_persona:available ? selectedId : null,
          model:{id:preferences.modelId, settings:preferences.modelSettings}, settings:preferences.settings});
      }, [model, choice, available]);
      useEffect(() => {
        if (chatId && available) app.serviceManager.events.emit({schema_id:PERSONA_SELECTED_EVENT_SCHEMA_ID,
          version:'1', data:{chat_id:chatId, persona_id:selectedId}}).catch(exc => setError(exc.message));
      }, [chatId, selectedId, available]);
      const choosePersona = event => {
        const id = event.target.value || null;
        const persona = personas.find(item => item.id === id);
        setError('');
        setChoice(previous => ({...previous, selectedId:id, name:persona?.name || null}));
        // An explicit no-AI choice affects this chat, not the remembered connector.
        if (persona) remember({persona_id:id, name:persona.name}).catch(exc => setError(exc.message));
      };
      const update = patch => setChoice(previous => ({...previous, preferences:{...previous.preferences,
        [selectedId]:{...preferences, ...patch}}}));
      const selectControl = (key, label, value, options, onChange, defaultLabel='Default') => h('label', {key},
        label + ' ', h('select', {'aria-label':label, value:value || '', onChange},
          h('option', {value:''}, defaultLabel), ...options.map(option => h('option', {key:option.id, value:option.id}, option.name || option.id))));
      const advanced = [];
      if (state?.model?.options?.length) advanced.push(selectControl('model','Model',preferences.modelId,state.model.options,
        event => update({modelId:event.target.value || null}), 'Default' + (state.model.current ? ': ' + state.model.current : '')));
      for (const [kind, fields] of [['modelSettings', state?.model?.settings || []], ['settings', state?.settings || []]]) {
        for (const field of fields) advanced.push(selectControl(kind + field.id, field.name || field.id,
          preferences[kind][field.id], field.options || [], event => update({[kind]:{...preferences[kind], [field.id]:event.target.value || null}})));
      }
      if (available) for (const control of controls?.getControls(selectedId) || []) {
        advanced.push(h(control.component, {key:control.id, personaId:selectedId, chatModel, model}));
      }
      const missing = !!selectedId && session?.ready && !available;
      return h('div', {className:'scpy-ai-picker'},
        h('label', {}, 'AI ', h('select', {'aria-label':'AI connector', value:selectedId || '', onChange:choosePersona,
          disabled:!choice || !session?.ready},
          h('option', {value:''}, choice ? 'Choose an AI connector' : 'Loading AI choice...'),
          missing ? h('option', {value:selectedId, disabled:true}, 'Unavailable: ' + (choice.name || selectedId)) : null,
          ...personas.map(persona => h('option', {key:persona.id, value:persona.id}, persona.name)))),
        missing ? h('span', {role:'status'}, 'Last connector unavailable. Choose or install it; no fallback is selected.') : null,
        error ? h('span', {role:'status'}, error) : null,
        advanced.length ? h('details', {}, h('summary', {}, 'Model and agent settings'), ...advanced) : null);
    }
    const originalCreate = factory.create.bind(factory);
    factory.create = (...args) => {
      const registry = originalCreate(...args);
      registry.hide('persona');
      registry.addItem('scpy-preferred-persona', {element:PreferredPicker, position:5});
      return registry;
    };
  }
};
