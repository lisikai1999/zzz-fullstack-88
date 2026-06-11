import api from './index'

export const triggerRun = (pipelineId) =>
  api.post(`/executions/pipelines/${pipelineId}/run`)

export const getRuns = (pipelineId = null, limit = 50) =>
  api.get('/executions', { params: { pipeline_id: pipelineId, limit } })

export const getRun = (runId) =>
  api.get(`/executions/${runId}`)

export const cancelRun = (runId) =>
  api.post(`/executions/${runId}/cancel`)

export const streamRun = (runId) => {
  const url = `/api/executions/${runId}/stream`
  return new EventSource(url)
}
