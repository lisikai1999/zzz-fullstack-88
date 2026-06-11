import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getLineageGraph, getTables, getUpstream, getDownstream, analyzeImpact, analyzeRootCause } from '../api/lineage'

export const useLineageStore = defineStore('lineage', () => {
  const tables = ref([])
  const tableEdges = ref([])
  const columns = ref([])
  const columnEdges = ref([])
  const selectedNode = ref(null)
  const viewMode = ref('table')
  const highlightedNodes = ref(new Set())
  const highlightedEdges = ref(new Set())
  const analysisResult = ref(null)
  const analysisType = ref(null) // 'impact' | 'root-cause'

  async function fetchGraph() {
    const { data } = await getLineageGraph(viewMode.value)
    tables.value = data.tables
    tableEdges.value = data.table_edges
    columns.value = data.columns || []
    columnEdges.value = data.column_edges || []
  }

  async function fetchTables() {
    const { data } = await getTables()
    tables.value = data
  }

  async function highlightUpstream(tableId) {
    const { data } = await getUpstream(tableId, 10)
    highlightedNodes.value = new Set(data.nodes.map(n => `table-${n.id}`))
    highlightedEdges.value = new Set(data.edges.map(e => `edge-${e.id}`))
  }

  async function highlightDownstream(tableId) {
    const { data } = await getDownstream(tableId, 10)
    highlightedNodes.value = new Set(data.nodes.map(n => `table-${n.id}`))
    highlightedEdges.value = new Set(data.edges.map(e => `edge-${e.id}`))
  }

  async function runImpactAnalysis(tableId, maxDepth = 10) {
    const { data } = await analyzeImpact({ table_id: tableId, max_depth: maxDepth })
    analysisResult.value = data
    analysisType.value = 'impact'
    // Highlight the source node + all affected downstream nodes on graph
    const nodeIds = new Set([`table-${tableId}`])
    data.affected.forEach(a => nodeIds.add(`table-${a.id}`))
    highlightedNodes.value = nodeIds
    // Highlight edges connecting these nodes
    const affectedIds = new Set([tableId, ...data.affected.map(a => a.id)])
    const edgeIds = new Set()
    tableEdges.value.forEach(e => {
      if (affectedIds.has(e.source_table_id) && affectedIds.has(e.target_table_id)) {
        edgeIds.add(`edge-${e.id}`)
      }
    })
    highlightedEdges.value = edgeIds
  }

  async function runRootCauseAnalysis(tableId, maxDepth = 10) {
    const { data } = await analyzeRootCause({ table_id: tableId, max_depth: maxDepth })
    analysisResult.value = data
    analysisType.value = 'root-cause'
    // Highlight target + all upstream nodes
    const nodeIds = new Set([`table-${tableId}`])
    data.upstream.forEach(u => nodeIds.add(`table-${u.id}`))
    highlightedNodes.value = nodeIds
    // Highlight edges connecting upstream nodes
    const upstreamIds = new Set([tableId, ...data.upstream.map(u => u.id)])
    const edgeIds = new Set()
    tableEdges.value.forEach(e => {
      if (upstreamIds.has(e.source_table_id) && upstreamIds.has(e.target_table_id)) {
        edgeIds.add(`edge-${e.id}`)
      }
    })
    highlightedEdges.value = edgeIds
  }

  function clearHighlight() {
    highlightedNodes.value = new Set()
    highlightedEdges.value = new Set()
    analysisResult.value = null
    analysisType.value = null
  }

  return {
    tables, tableEdges, columns, columnEdges,
    selectedNode, viewMode, highlightedNodes, highlightedEdges,
    analysisResult, analysisType,
    fetchGraph, fetchTables, highlightUpstream, highlightDownstream,
    runImpactAnalysis, runRootCauseAnalysis, clearHighlight,
  }
})
