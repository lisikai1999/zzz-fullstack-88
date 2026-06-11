import { ref, onMounted, onUnmounted, watch } from 'vue'
import cytoscape from 'cytoscape'
import dagre from 'cytoscape-dagre'

cytoscape.use(dagre)

export function useCytoscape(containerRef, options = {}) {
  const cy = ref(null)

  const defaultStyle = [
    {
      selector: 'node',
      style: {
        'background-color': '#409eff',
        'label': 'data(label)',
        'color': '#303133',
        'text-valign': 'center',
        'text-halign': 'center',
        'font-size': '12px',
        'width': 'label',
        'height': 30,
        'padding': '10px',
        'shape': 'roundrectangle',
        'text-wrap': 'wrap',
        'text-max-width': '120px',
      }
    },
    {
      selector: 'node.column-node',
      style: {
        'background-color': '#67c23a',
        'font-size': '10px',
        'height': 24,
        'padding': '6px',
      }
    },
    {
      selector: 'edge',
      style: {
        'width': 2,
        'line-color': '#c0c4cc',
        'target-arrow-color': '#c0c4cc',
        'target-arrow-shape': 'triangle',
        'curve-style': 'bezier',
        'arrow-scale': 0.8,
      }
    },
    {
      selector: '.highlighted',
      style: {
        'background-color': '#e6a23c',
        'line-color': '#e6a23c',
        'target-arrow-color': '#e6a23c',
        'width': 3,
      }
    },
    {
      selector: ':selected',
      style: {
        'background-color': '#f56c6c',
        'border-width': 2,
        'border-color': '#f56c6c',
      }
    },
    {
      selector: 'node.running',
      style: { 'background-color': '#409eff' }
    },
    {
      selector: 'node.success',
      style: { 'background-color': '#67c23a' }
    },
    {
      selector: 'node.failed',
      style: { 'background-color': '#f56c6c' }
    },
    {
      selector: 'node.pending',
      style: { 'background-color': '#909399' }
    },
    {
      selector: 'node.skipped',
      style: { 'background-color': '#e6a23c' }
    },
  ]

  function init() {
    if (!containerRef.value) return
    cy.value = cytoscape({
      container: containerRef.value,
      style: options.style || defaultStyle,
      layout: { name: 'preset' },
      elements: [],
      userZoomingEnabled: true,
      userPanningEnabled: true,
      boxSelectionEnabled: false,
      ...options.cyOptions,
    })
  }

  function setElements(elements) {
    if (!cy.value) return
    cy.value.elements().remove()
    cy.value.add(elements)
  }

  function runLayout(layoutName = 'dagre', layoutOptions = {}) {
    if (!cy.value) return
    const defaults = {
      name: layoutName,
      rankDir: 'LR',
      nodeSep: 60,
      rankSep: 100,
      animate: true,
      animationDuration: 300,
    }
    cy.value.layout({ ...defaults, ...layoutOptions }).run()
  }

  function highlightElements(nodeIds, edgeIds) {
    if (!cy.value) return
    cy.value.elements().removeClass('highlighted')
    nodeIds.forEach(id => {
      const ele = cy.value.getElementById(id)
      if (ele.length) ele.addClass('highlighted')
    })
    edgeIds.forEach(id => {
      const ele = cy.value.getElementById(id)
      if (ele.length) ele.addClass('highlighted')
    })
  }

  function clearHighlight() {
    if (!cy.value) return
    cy.value.elements().removeClass('highlighted')
  }

  function destroy() {
    if (cy.value) {
      cy.value.destroy()
      cy.value = null
    }
  }

  onMounted(init)
  onUnmounted(destroy)

  return { cy, init, setElements, runLayout, highlightElements, clearHighlight, destroy }
}
