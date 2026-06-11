import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getRuns, getRun } from '../api/executions'

export const useExecutionStore = defineStore('execution', () => {
  const runs = ref([])
  const currentRun = ref(null)
  const nodeStatuses = ref({})
  let eventSource = null

  async function fetchRuns(pipelineId = null) {
    const { data } = await getRuns(pipelineId)
    runs.value = data
  }

  async function fetchRun(runId) {
    const { data } = await getRun(runId)
    currentRun.value = data
    // Initialize node statuses from fetched data
    if (data.node_executions) {
      const statuses = {}
      data.node_executions.forEach(ne => {
        statuses[ne.node_key || ne.node_id] = ne.status
      })
      nodeStatuses.value = statuses
    }
  }

  function connectSSE(runId) {
    disconnectSSE()
    const url = `/api/executions/${runId}/stream`
    eventSource = new EventSource(url)

    eventSource.onmessage = (event) => {
      const data = JSON.parse(event.data)

      if (data.type === 'node_status') {
        nodeStatuses.value = { ...nodeStatuses.value, [data.node_key]: data.status }
        // Update in currentRun too
        if (currentRun.value?.node_executions) {
          const ne = currentRun.value.node_executions.find(n => n.node_key === data.node_key)
          if (ne) ne.status = data.status
        }
      } else if (data.type === 'run_status') {
        if (currentRun.value) {
          currentRun.value.status = data.status
        }
        // Update in runs list
        const run = runs.value.find(r => r.id === runId)
        if (run) run.status = data.status

        if (['success', 'failed', 'cancelled'].includes(data.status)) {
          disconnectSSE()
          fetchRuns()
        }
      }
      // heartbeat is ignored
    }

    eventSource.onerror = () => {
      disconnectSSE()
    }
  }

  function disconnectSSE() {
    if (eventSource) {
      eventSource.close()
      eventSource = null
    }
  }

  return { runs, currentRun, nodeStatuses, fetchRuns, fetchRun, connectSSE, disconnectSSE }
})
