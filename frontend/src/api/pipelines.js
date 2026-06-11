import api from './index'

export const getPipelines = () =>
  api.get('/pipelines')

export const getPipeline = (id) =>
  api.get(`/pipelines/${id}`)

export const createPipeline = (data) =>
  api.post('/pipelines', data)

export const updatePipeline = (id, data) =>
  api.put(`/pipelines/${id}`, data)

export const deletePipeline = (id) =>
  api.delete(`/pipelines/${id}`)

export const saveLayout = (id, layout) =>
  api.put(`/pipelines/${id}/layout`, layout)

export const validatePipeline = (id) =>
  api.post(`/pipelines/${id}/validate`)
