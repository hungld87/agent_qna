import argparse

from graph_rag.pipeline import index_documents
from graph_rag.query import answer_question



def main() -> None:
    parser = argparse.ArgumentParser(description="GraphRAG hybrid flow with Neo4j + Qdrant")
    sub = parser.add_subparsers(dest="command", required=True)

    p_index = sub.add_parser("index", help="Index txt files from input dir")
    p_index.add_argument("--input-dir", default="input", help="Input directory containing .txt files")

    p_query = sub.add_parser("query", help="Ask question with hybrid retrieval")
    p_query.add_argument("question", help="User question")

    args = parser.parse_args()

    if args.command == "index":
        index_documents(args.input_dir)
        return

    if args.command == "query":
        print(answer_question(args.question))


if __name__ == "__main__":
    main()
