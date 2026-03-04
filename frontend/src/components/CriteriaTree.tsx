import { useState } from 'react'

interface RuleNode {
  rule_id: string
  rule_text: string
  operator?: string
  rules?: RuleNode[]
}

function TreeNode({ node, depth = 0 }: { node: RuleNode; depth?: number }) {
  const [expanded, setExpanded] = useState(true)
  const hasChildren = node.rules && node.rules.length > 0

  return (
    <div className={depth > 0 ? 'ml-6 border-l-2 border-gray-200 pl-4' : ''}>
      <div className="flex items-start gap-2 py-2 group">
        {hasChildren ? (
          <button
            onClick={() => setExpanded(!expanded)}
            className="mt-0.5 flex-shrink-0 w-5 h-5 flex items-center justify-center rounded hover:bg-gray-200 transition-colors text-gray-400"
          >
            <svg
              className={`w-3.5 h-3.5 transition-transform ${expanded ? 'rotate-90' : ''}`}
              fill="currentColor"
              viewBox="0 0 20 20"
            >
              <path fillRule="evenodd" d="M7.293 14.707a1 1 0 010-1.414L10.586 10 7.293 6.707a1 1 0 011.414-1.414l4 4a1 1 0 010 1.414l-4 4a1 1 0 01-1.414 0z" clipRule="evenodd" />
            </svg>
          </button>
        ) : (
          <div className="mt-0.5 flex-shrink-0 w-5 h-5 flex items-center justify-center">
            <div className="w-1.5 h-1.5 rounded-full bg-gray-300" />
          </div>
        )}

        <div className="flex-1 min-w-0">
          <div className="flex items-start gap-2">
            <span className="text-xs font-mono text-gray-400 mt-0.5 flex-shrink-0">
              {node.rule_id}
            </span>
            {node.operator && (
              <span
                className={`flex-shrink-0 mt-0.5 px-1.5 py-0 rounded text-[10px] font-bold tracking-wider ${
                  node.operator === 'AND'
                    ? 'bg-blue-100 text-blue-700'
                    : 'bg-amber-100 text-amber-700'
                }`}
              >
                {node.operator}
              </span>
            )}
          </div>
          <p className="text-sm text-gray-700 mt-0.5 leading-relaxed">{node.rule_text}</p>
        </div>
      </div>

      {hasChildren && expanded && (
        <div className="mt-1">
          {node.rules!.map((child) => (
            <TreeNode key={child.rule_id} node={child} depth={depth + 1} />
          ))}
        </div>
      )}
    </div>
  )
}

export default function CriteriaTree({ rules }: { rules: RuleNode }) {
  return (
    <div className="bg-white rounded-lg border border-gray-200 p-4">
      <TreeNode node={rules} />
    </div>
  )
}
