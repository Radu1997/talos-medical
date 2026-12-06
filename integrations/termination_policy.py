def termination_status(generated_tokens, max_tokens, eos_rank, turn_rank):
    if isinstance(generated_tokens, bool) or not isinstance(generated_tokens, int):
        raise ValueError("generated_tokens must be an integer")
    if isinstance(max_tokens, bool) or not isinstance(max_tokens, int):
        raise ValueError("max_tokens must be an integer")
    if isinstance(eos_rank, bool) or not isinstance(eos_rank, int):
        raise ValueError("eos_rank must be an integer")
    if isinstance(turn_rank, bool) or not isinstance(turn_rank, int):
        raise ValueError("turn_rank must be an integer")
    if max_tokens <= 0:
        raise ValueError("max_tokens must be positive")
    if generated_tokens < 0:
        raise ValueError("generated_tokens must be non-negative")
    if generated_tokens > max_tokens:
        raise ValueError("generated_tokens must not exceed max_tokens")
    if eos_rank <= 0:
        raise ValueError("eos_rank must be positive")
    if turn_rank <= 0:
        raise ValueError("turn_rank must be positive")
    if generated_tokens == max_tokens:
        return 'capped'
    if eos_rank == 1:
        return 'natural_eos'
    if turn_rank == 1:
        return 'natural_turn'
    return 'continue'

def should_stop(generated_tokens, max_tokens, eos_rank, turn_rank):
    return termination_status(generated_tokens, max_tokens, eos_rank, turn_rank) != 'continue'
