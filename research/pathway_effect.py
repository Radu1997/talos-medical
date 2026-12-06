def pathway_effect(weights, effects):
    return sum([weights[i] * effects[i] for i in range(len(weights))])
