import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getPipelines, getPipeline, saveLayout, validatePipeline } from '../api/pipelines'

export const usePipelineStore = defineStore('pipeline', () => {
  const pipelines = ref([])
  const currentPipeline = ref(null)
  const nodes = ref([])
  const edges = ref([])
  const selectedNode = ref(null)
  const validationResult = ref(null)

  async function fetchPipelines() {
    const { data } = await getPipelines()
    pipelines.value = data
  }

  async function fetchPipeline(id) {
    const { data } = await getPipeline(id)
    currentPipeline.value = data
    nodes.value = data.nodes || []
    edges.value = data.edges || []
  }

  async function saveCurrentLayout(pipelineId) {
    const layout = {
      nodes: nodes.value.map(n => ({
        node_key: n.node_key,
        node_type: n.node_type,
        label: n.label,
        config: n.config || {},
        position_x: n.position_x,
        position_y: n.position_y,
      })),
      edges: edges.value.map(e => ({
        source_node_key: e.source_key,
        target_node_key: e.target_key,
        trigger_type: e.trigger_type || 'on_success',
      })),
    }
    const { data } = await saveLayout(pipelineId, layout)
    currentPipeline.value = data
    nodes.value = data.nodes || []
    edges.value = data.edges || []
  }

  async function validate(pipelineId) {
    const { data } = await validatePipeline(pipelineId)
    validationResult.value = data
    return data
  }

  function addNode(node) {
    nodes.value.push(node)
  }

  function addEdge(edge) {
    edges.value.push(edge)
  }

  function removeNode(nodeKey) {
    nodes.value = nodes.value.filter(n => n.node_key !== nodeKey)
    edges.value = edges.value.filter(e => e.source_key !== nodeKey && e.target_key !== nodeKey)
  }

  function updateNodePosition(nodeKey, x, y) {
    const node = nodes.value.find(n => n.node_key === nodeKey)
    if (node) {
      node.position_x = x
      node.position_y = y
    }
  }

  return {
    pipelines, currentPipeline, nodes, edges, selectedNode, validationResult,
    fetchPipelines, fetchPipeline, saveCurrentLayout, validate,
    addNode, addEdge, removeNode, updateNodePosition,
  }
})
